from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from datetime import datetime, timezone
from copy import deepcopy
from pathlib import Path
import hashlib, json, os, time, uuid, random

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "ledger.json"
SUPPLIERS_FILE = ROOT / "suppliers.json"
AUDIT_FILE = ROOT / "audit.json"
app = Flask(__name__, static_folder="frontend")
CORS(app)

def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def digest_bytes(value):
    return hashlib.sha256(value if isinstance(value, bytes) else str(value).encode("utf-8")).hexdigest()

def hash_obj(obj):
    return digest_bytes(canonical(obj).encode("utf-8"))

def transaction_hash(tx):
    return hash_obj(tx)

def merkle_root(transactions):
    if not transactions:
        return digest_bytes(b"ERM_EMPTY_MERKLE")
    layer = [transaction_hash(tx) for tx in transactions]
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        layer = [digest_bytes(bytes.fromhex(layer[i]) + bytes.fromhex(layer[i+1]))
                 for i in range(0, len(layer), 2)]
    return layer[0]

def merkle_proof(transactions, target_index):
    if target_index < 0 or target_index >= len(transactions):
        raise IndexError("Transaction index out of range")
    layer = [transaction_hash(tx) for tx in transactions]
    idx = target_index
    proof = []
    while len(layer) > 1:
        if len(layer) % 2:
            layer.append(layer[-1])
        sibling_idx = idx - 1 if idx % 2 else idx + 1
        proof.append({"side": "left" if sibling_idx < idx else "right", "hash": layer[sibling_idx]})
        layer = [digest_bytes(bytes.fromhex(layer[i]) + bytes.fromhex(layer[i+1]))
                 for i in range(0, len(layer), 2)]
        idx //= 2
    return {"leaf_hash": transaction_hash(transactions[target_index]), "proof": proof, "root": layer[0]}

def verify_merkle_proof(leaf_hash, proof, root):
    current = leaf_hash
    for step in proof:
        left, right = (step["hash"], current) if step["side"] == "left" else (current, step["hash"])
        current = digest_bytes(bytes.fromhex(left) + bytes.fromhex(right))
    return current == root

def block_payload(block):
    fields = ["index", "version", "timestamp", "previous_hash", "transactions", "merkle_root", "nonce", "difficulty", "metadata"]
    return {k: block.get(k) for k in fields}

def block_hash(block):
    return hash_obj(block_payload(block))

def mine_block(block, max_attempts=1_000_000):
    difficulty = int(block.get("difficulty", 0))
    if not 0 <= difficulty <= 4:
        raise ValueError("Difficulty must be between 0 and 4")
    started = time.perf_counter()
    for nonce in range(max_attempts):
        block["nonce"] = nonce
        candidate = block_hash(block)
        if candidate.startswith("0" * difficulty):
            block["hash"] = candidate
            return {"attempts": nonce + 1, "elapsed_ms": round((time.perf_counter()-started)*1000, 3)}
    raise TimeoutError("Mining attempt limit reached. Reduce difficulty and retry.")

def make_block(index, txs, previous_hash, difficulty=0, metadata=None):
    block = {
        "index": index, "version": 1, "timestamp": utc_now(),
        "previous_hash": previous_hash, "transactions": deepcopy(txs),
        "merkle_root": merkle_root(txs), "nonce": 0,
        "difficulty": int(difficulty), "metadata": metadata or {"created_by": "ERM educational prototype"}
    }
    mining = mine_block(block)
    block["mining"] = mining
    return block

def make_genesis():
    tx = [{"id": "GENESIS-ERM", "type": "GENESIS", "message": "ERM Secured Business Records initialized"}]
    b = make_block(0, tx, "0" * 64, 0, {"created_by": "ERM", "purpose": "genesis"})
    return b

def verify_blocks(blocks):
    errors = []
    tx_count = 0
    if not blocks:
        return {"valid": False, "blocks_checked": 0, "transactions_checked": 0,
                "errors": [{"block": None, "reason": "Ledger is empty", "code": "EMPTY_LEDGER"}]}
    for i, b in enumerate(blocks):
        txs = b.get("transactions", [])
        if not isinstance(txs, list):
            errors.append({"block": i, "reason": "Transactions field must be a list", "code": "TRANSACTIONS_INVALID"})
            txs = []
        tx_count += len(txs)
        expected_prev = "0" * 64 if i == 0 else blocks[i-1].get("hash")
        if b.get("index") != i:
            errors.append({"block": i, "reason": "Block index does not match chain position", "code": "INDEX_MISMATCH"})
        if b.get("previous_hash") != expected_prev:
            errors.append({"block": i, "reason": "Previous hash reference does not match preceding block", "code": "PREVIOUS_HASH_MISMATCH"})
        calculated_root = merkle_root(txs)
        if b.get("merkle_root") != calculated_root:
            errors.append({"block": i, "reason": "Transaction Merkle root does not match transaction data", "code": "MERKLE_ROOT_MISMATCH"})
        calculated_hash = block_hash(b)
        if b.get("hash") != calculated_hash:
            errors.append({"block": i, "reason": "Stored block hash does not match canonical block contents", "code": "BLOCK_HASH_MISMATCH"})
        try:
            difficulty = int(b.get("difficulty", 0))
            pow_valid = 0 <= difficulty <= 4 and calculated_hash.startswith("0" * difficulty)
        except (TypeError, ValueError):
            pow_valid = False
        if not pow_valid:
            errors.append({"block": i, "reason": "Proof of work does not satisfy the declared difficulty", "code": "PROOF_OF_WORK_INVALID"})
        if i == 0 and (not txs or not isinstance(txs[0], dict) or txs[0].get("type") != "GENESIS" or b.get("previous_hash") != "0" * 64):
            errors.append({"block": 0, "reason": "Genesis block configuration is invalid", "code": "GENESIS_INVALID"})
    return {"valid": not errors, "blocks_checked": len(blocks), "transactions_checked": tx_count,
            "merkle_roots_valid": not any(e["code"] == "MERKLE_ROOT_MISMATCH" for e in errors),
            "previous_hashes_valid": not any(e["code"] == "PREVIOUS_HASH_MISMATCH" for e in errors),
            "proof_of_work_valid": not any(e["code"] == "PROOF_OF_WORK_INVALID" for e in errors),
            "errors": errors, "first_failure": errors[0] if errors else None, "verified_at": utc_now()}

def write_json(path, value):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)

def read_json(path, default):
    if not path.exists():
        return deepcopy(default)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return deepcopy(default)

def audit(action, outcome, details=None):
    records = read_json(AUDIT_FILE, [])
    records.append({"id": str(uuid.uuid4()), "timestamp": utc_now(), "action": action,
                    "outcome": outcome, "details": details or {}})
    write_json(AUDIT_FILE, records[-5000:])

def initial_blocks():
    blocks = [make_genesis()]
    samples = [
        {"id":"PO-1001","type":"Purchase Order","supplier":"Apex Components","amount":125000,"status":"Approved","department":"Procurement","description":"Component procurement"},
        {"id":"SH-1002","type":"Shipment","supplier":"Northstar Logistics","amount":18500,"status":"In Transit","department":"Operations","description":"Shipment tracking"},
        {"id":"INV-1003","type":"Invoice","supplier":"GreenLeaf Packaging","amount":42000,"status":"Pending","department":"Finance","description":"Packaging invoice"},
        {"id":"PAY-1004","type":"Payment","supplier":"Apex Components","amount":75000,"status":"Completed","department":"Finance","description":"Supplier payment"}
    ]
    for tx in samples:
        blocks.append(make_block(len(blocks), [tx], blocks[-1]["hash"], 0))
    return blocks

blocks = read_json(DATA_FILE, [])
# Migrate the earlier educational schema, which stored one item under the `data` field.
# Rebuild the chain in the new canonical format rather than pretending old hashes cover new fields.
if blocks and "data" in blocks[0] and "transactions" not in blocks[0]:
    legacy_records = [b.get("data", {}) for b in blocks if b.get("data", {}).get("type") != "GENESIS"]
    blocks = [make_genesis()]
    for record in legacy_records:
        blocks.append(make_block(len(blocks), [record], blocks[-1]["hash"], 0))
    write_json(DATA_FILE, blocks)
if not blocks:
    blocks = initial_blocks()
    write_json(DATA_FILE, blocks)
suppliers = read_json(SUPPLIERS_FILE, [
    {"name":"Apex Components","category":"Electronics","city":"Mumbai"},
    {"name":"Northstar Logistics","category":"Logistics","city":"Pune"},
    {"name":"GreenLeaf Packaging","category":"Packaging","city":"Nashik"}
])
write_json(SUPPLIERS_FILE, suppliers)
labs = {}
simulations = {}

def save_ledger():
    write_json(DATA_FILE, blocks)

def all_transactions(source=None):
    src = source if source is not None else blocks
    return [tx for b in src for tx in b.get("transactions", []) if tx.get("type") != "GENESIS"]

@app.get("/")
def index():
    return send_from_directory("frontend", "index.html")

@app.get("/api/health")
def health():
    return jsonify({"status":"ok","service":"ERM API","ledger_valid":verify_blocks(blocks)["valid"]})

@app.get("/api/dashboard")
def dashboard():
    txs = all_transactions()
    verification = verify_blocks(blocks)
    statuses = {}
    for tx in txs:
        s = str(tx.get("status", "Unspecified"))
        statuses[s] = statuses.get(s, 0) + 1
    audit_log = read_json(AUDIT_FILE, [])
    return jsonify({"blocks": len(blocks), "transactions": len(txs), "suppliers": len(suppliers),
        "integrity": verification, "latest_block": blocks[-1] if blocks else None,
        "verification_successes": sum(1 for x in audit_log if x["action"] == "verify" and x["outcome"] == "success"),
        "integrity_violations": sum(1 for x in audit_log if x["action"] == "verify" and x["outcome"] == "failure"),
        "statuses": statuses, "recent_transactions": txs[-8:][::-1]})

@app.get("/api/chain")
def get_chain():
    return jsonify({"blocks": blocks, "verification": verify_blocks(blocks)})

@app.get("/api/transactions")
def get_transactions():
    return jsonify(all_transactions())

@app.post("/api/transactions")
def add_transaction():
    data = request.get_json(silent=True) or {}
    required = ["id", "type", "supplier", "amount", "status", "department"]
    missing = [k for k in required if data.get(k) is None or str(data.get(k)).strip() == ""]
    if missing:
        return jsonify({"error":"Missing required fields","fields":missing}), 400
    if any(str(tx.get("id","")).lower() == str(data["id"]).strip().lower() for tx in all_transactions()):
        return jsonify({"error":"Transaction ID already exists"}), 409
    try:
        amount = float(data["amount"])
        if amount < 0: raise ValueError()
    except (TypeError, ValueError):
        return jsonify({"error":"Amount must be a non negative number"}), 400
    data["id"] = str(data["id"]).strip()
    data["amount"] = amount
    data["created_at"] = utc_now()
    block = make_block(len(blocks), [data], blocks[-1]["hash"], 0)
    blocks.append(block)
    save_ledger()
    audit("transaction_create", "success", {"transaction_id": data["id"], "block": block["index"]})
    return jsonify({"message":"Transaction committed", "block":block}), 201

@app.get("/api/suppliers")
def get_suppliers():
    return jsonify(suppliers)

@app.post("/api/suppliers")
def add_supplier():
    data = request.get_json(silent=True) or {}
    name, city = str(data.get("name","")).strip(), str(data.get("city","")).strip()
    category = str(data.get("category","Other")).strip() or "Other"
    if not name or not city:
        return jsonify({"error":"Supplier name and city are required"}), 400
    if any(s["name"].lower() == name.lower() for s in suppliers):
        return jsonify({"error":"Supplier already exists"}), 409
    supplier = {"name":name, "category":category, "city":city}
    suppliers.append(supplier)
    write_json(SUPPLIERS_FILE, suppliers)
    audit("supplier_create", "success", {"supplier":name})
    return jsonify(supplier), 201

@app.get("/api/verify")
@app.post("/api/verify")
def verify():
    result = verify_blocks(blocks)
    audit("verify", "success" if result["valid"] else "failure",
          {"blocks_checked":result["blocks_checked"], "errors":len(result["errors"])})
    return jsonify(result)

@app.post("/api/lab/sessions")
def create_lab():
    session_id = str(uuid.uuid4())
    labs[session_id] = {"original":deepcopy(blocks), "working":deepcopy(blocks), "created_at":utc_now(), "changes":[]}
    audit("lab_create", "success", {"session_id":session_id})
    return jsonify({"session_id":session_id, "blocks":labs[session_id]["working"],
                    "verification":verify_blocks(labs[session_id]["working"])}), 201

@app.get("/api/lab/sessions/<session_id>")
def get_lab(session_id):
    lab = labs.get(session_id)
    if not lab: return jsonify({"error":"Laboratory session not found. Create a new session."}), 404
    return jsonify({"session_id":session_id,"blocks":lab["working"],"changes":lab["changes"],
                    "verification":verify_blocks(lab["working"])})

@app.post("/api/lab/sessions/<session_id>/tamper")
def tamper_lab(session_id):
    lab = labs.get(session_id)
    if not lab: return jsonify({"error":"Laboratory session not found"}), 404
    req = request.get_json(silent=True) or {}
    block_index = int(req.get("block_index", max(1, len(lab["working"])-1)))
    if block_index < 1 or block_index >= len(lab["working"]):
        return jsonify({"error":"Select a business block from index 1 onward"}), 400
    mode = req.get("mode","change_amount")
    b = lab["working"][block_index]
    txs = b.get("transactions", [])
    if not txs: return jsonify({"error":"Selected block contains no transaction"}), 400
    tx = txs[0]
    before = {"transaction":deepcopy(tx), "block_hash":b.get("hash"), "merkle_root":b.get("merkle_root")}
    if mode == "change_amount":
        tx["amount"] = float(tx.get("amount",0)) + 1
    elif mode == "change_supplier":
        tx["supplier"] = str(tx.get("supplier","Unknown")) + " (modified)"
    elif mode == "change_timestamp":
        b["timestamp"] = "2000-01-01T00:00:00Z"
    elif mode == "change_previous_hash":
        b["previous_hash"] = "f" * 64
    elif mode == "change_stored_hash":
        b["hash"] = "f" * 64
    elif mode == "recalculate_one":
        b["merkle_root"] = merkle_root(txs)
        b["hash"] = block_hash(b)
    elif mode == "rewrite_suffix":
        # Educational demonstration: recalculates the selected block and every later block.
        # This is explicitly confined to the lab copy.
        b["merkle_root"] = merkle_root(txs)
        b["hash"] = block_hash(b)
        for j in range(block_index+1, len(lab["working"])):
            lab["working"][j]["previous_hash"] = lab["working"][j-1]["hash"]
            lab["working"][j]["merkle_root"] = merkle_root(lab["working"][j].get("transactions", []))
            lab["working"][j]["hash"] = block_hash(lab["working"][j])
    elif mode == "change_data_keep_merkle":
        tx["description"] = str(tx.get("description","")) + " (altered, original Merkle root retained)"
    else:
        return jsonify({"error":"Unsupported tampering mode"}), 400
    after = {"transaction":deepcopy(tx), "block_hash":b.get("hash"),
             "recalculated_hash":block_hash(b), "merkle_root":b.get("merkle_root")}
    change = {"timestamp":utc_now(),"block_index":block_index,"mode":mode,"before":before,"after":after}
    lab["changes"].append(change)
    result = verify_blocks(lab["working"])
    audit("lab_tamper", "success", {"session_id":session_id,"mode":mode,"block":block_index,"verification_valid":result["valid"]})
    return jsonify({"change":change,"verification":result,"blocks":lab["working"]})

@app.post("/api/lab/sessions/<session_id>/verify")
def verify_lab(session_id):
    lab = labs.get(session_id)
    if not lab: return jsonify({"error":"Laboratory session not found"}), 404
    result = verify_blocks(lab["working"])
    audit("lab_verify", "success" if result["valid"] else "failure", {"session_id":session_id,"errors":len(result["errors"])})
    return jsonify(result)

@app.post("/api/lab/sessions/<session_id>/reset")
def reset_lab(session_id):
    lab = labs.get(session_id)
    if not lab: return jsonify({"error":"Laboratory session not found"}), 404
    lab["working"] = deepcopy(lab["original"])
    lab["changes"] = []
    audit("lab_reset", "success", {"session_id":session_id})
    return jsonify({"message":"Laboratory copy restored from its original snapshot. Main ledger unchanged.",
                    "blocks":lab["working"],"verification":verify_blocks(lab["working"])})

@app.post("/api/simulation/run")
def simulation_run():
    req = request.get_json(silent=True) or {}
    count = max(1, min(int(req.get("blocks", 4)), 20))
    per_block = max(1, min(int(req.get("transactions_per_block", 2)), 10))
    difficulty = max(0, min(int(req.get("difficulty", 1)), 3))
    types = req.get("types") or ["Purchase Order","Invoice","Payment","Shipment"]
    if not isinstance(types, list) or not types: types = ["Invoice"]
    sid = str(uuid.uuid4())
    sim_blocks = [make_genesis()]
    total_attempts = 0
    started = time.perf_counter()
    tx_num = 1
    try:
        for bi in range(count):
            txs = []
            for _ in range(per_block):
                txs.append({"id":f"SIM-{tx_num:04d}","type":types[(tx_num-1)%len(types)],
                    "supplier":f"Demo Supplier {(tx_num%5)+1}","amount":round(1000 + tx_num*127.35,2),
                    "status":"Simulated","department":["Procurement","Finance","Operations"][tx_num%3],
                    "description":"Fictional educational simulation transaction"})
                tx_num += 1
            b = {"index":len(sim_blocks),"version":1,"timestamp":utc_now(),"previous_hash":sim_blocks[-1]["hash"],
                 "transactions":txs,"merkle_root":merkle_root(txs),"nonce":0,"difficulty":difficulty,
                 "metadata":{"created_by":"simulation","simulation_id":sid}}
            mining = mine_block(b, max_attempts=250000)
            total_attempts += mining["attempts"]
            b["mining"] = mining
            sim_blocks.append(b)
    except (TimeoutError, ValueError) as exc:
        return jsonify({"error":str(exc),"hint":"Reduce the difficulty or number of blocks."}), 400
    elapsed = round((time.perf_counter()-started)*1000, 3)
    result = {"simulation_id":sid,"blocks":sim_blocks,"verification":verify_blocks(sim_blocks),
              "metrics":{"business_blocks":count,"transactions":count*per_block,"mining_attempts":total_attempts,
                         "elapsed_ms":elapsed,"difficulty":difficulty}}
    simulations[sid] = result
    audit("simulation_run", "success", {"simulation_id":sid,"blocks":count,"difficulty":difficulty})
    return jsonify(result)

@app.get("/api/simulation/<sid>")
def get_simulation(sid):
    result = simulations.get(sid)
    if not result: return jsonify({"error":"Simulation not found"}), 404
    return jsonify(result)

@app.get("/api/audit")
def get_audit():
    return jsonify(read_json(AUDIT_FILE, [])[-500:][::-1])

@app.get("/api/ledger/blocks/<int:block_index>/transactions/<int:tx_index>/proof")
def get_merkle_proof(block_index, tx_index):
    if block_index < 0 or block_index >= len(blocks):
        return jsonify({"error":"Block not found"}), 404
    txs = blocks[block_index].get("transactions", [])
    try:
        result = merkle_proof(txs, tx_index)
    except IndexError:
        return jsonify({"error":"Transaction index not found"}), 404
    result["verified"] = verify_merkle_proof(result["leaf_hash"], result["proof"], blocks[block_index]["merkle_root"])
    result["block_index"] = block_index
    result["transaction_index"] = tx_index
    return jsonify(result)

@app.get("/api/export/verification")
def export_verification():
    result = verify_blocks(blocks)
    result["ledger_id"] = digest_bytes((blocks[0].get("hash","") if blocks else "empty").encode())
    result["exported_at"] = utc_now()
    audit("verification_export", "success", {"valid":result["valid"]})
    return jsonify(result)

@app.post("/api/reset")
def reset():
    global blocks
    blocks = initial_blocks()
    save_ledger()
    audit("ledger_reset", "success", {"blocks":len(blocks)})
    return jsonify({"message":"Demo ledger reset to its sample records","blocks":len(blocks)})

if __name__ == "__main__":
    app.run(host=os.getenv("HOST","127.0.0.1"), port=int(os.getenv("PORT","5000")), debug=False)
