import unittest
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as erm

class BlockchainTests(unittest.TestCase):
    def test_canonical_hash_is_deterministic(self):
        self.assertEqual(erm.hash_obj({"b": 2, "a": 1}), erm.hash_obj({"a": 1, "b": 2}))

    def test_merkle_root_and_proof(self):
        txs = [{"id": "A"}, {"id": "B"}, {"id": "C"}]
        proof = erm.merkle_proof(txs, 2)
        self.assertEqual(proof["root"], erm.merkle_root(txs))
        self.assertTrue(erm.verify_merkle_proof(proof["leaf_hash"], proof["proof"], proof["root"]))

    def test_valid_chain_passes(self):
        test_chain = erm.initial_blocks()
        result = erm.verify_blocks(test_chain)
        self.assertTrue(result["valid"], result["errors"])

    def test_transaction_modification_fails(self):
        test_chain = erm.initial_blocks()
        altered = copy.deepcopy(test_chain)
        altered[1]["transactions"][0]["amount"] += 5
        result = erm.verify_blocks(altered)
        self.assertFalse(result["valid"])
        codes = {e["code"] for e in result["errors"]}
        self.assertIn("MERKLE_ROOT_MISMATCH", codes)
        self.assertIn("BLOCK_HASH_MISMATCH", codes)

    def test_previous_link_modification_fails(self):
        test_chain = erm.initial_blocks()
        altered = copy.deepcopy(test_chain)
        altered[2]["previous_hash"] = "f" * 64
        result = erm.verify_blocks(altered)
        self.assertFalse(result["valid"])
        self.assertIn("PREVIOUS_HASH_MISMATCH", {e["code"] for e in result["errors"]})

    def test_lab_changes_copy_not_main_ledger(self):
        client = erm.app.test_client()
        main_before = copy.deepcopy(erm.blocks)
        created = client.post("/api/lab/sessions", json={})
        self.assertEqual(created.status_code, 201)
        sid = created.get_json()["session_id"]
        changed = client.post(f"/api/lab/sessions/{sid}/tamper",
                              json={"block_index": 1, "mode": "change_amount"})
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(erm.blocks, main_before)
        self.assertFalse(changed.get_json()["verification"]["valid"])

    def test_proof_of_work(self):
        b = {"index": 1, "version": 1, "timestamp": "test", "previous_hash": "0"*64,
             "transactions": [], "merkle_root": erm.merkle_root([]), "nonce": 0,
             "difficulty": 1, "metadata": {}}
        result = erm.mine_block(b)
        self.assertTrue(b["hash"].startswith("0"))
        self.assertGreaterEqual(result["attempts"], 1)
        self.assertEqual(erm.block_hash(b), b["hash"])

if __name__ == "__main__":
    unittest.main()
