# ERM — Secured Business Records

> An educational blockchain ledger for enterprise record keeping, with a Flask backend, a monochrome web dashboard, tamper-detection lab, and an optional Hyperledger Fabric chaincode extension.

Built as a project for the **Blockchain for Enterprise** subject.

## Overview

ERM shows how a blockchain secures business records such as purchase orders and supplier transactions. Every record sits in a hash-linked block. Change any past record and verification fails, and the tampering lab shows exactly which check caught it.

This is a **single-server educational prototype**, not a decentralised network (see [Limitations](#limitations)).

## Features

- **SHA-256 hash chain** with canonical JSON hashing and a deterministic genesis block
- **Merkle trees**: per-block Merkle roots and verifiable transaction proofs
- **Proof-of-work simulation**: configurable difficulty, measured attempts and mining time
- **Chain verification**: block hash, previous-hash link, Merkle root, genesis rules, and proof of work
- **Tampering lab**: edit an isolated copy of the chain, watch verification fail, reset from snapshot
- **Business modules**: transaction management and a supplier registry
- **Audit trail** of significant operations, plus **JSON verification report** export
- **Block explorer** and dashboard with metrics computed from persisted data
- **Hyperledger Fabric extension**: Go chaincode and a deployment recipe, plus a browser-based Fabric cloud-lab simulation (endorse, order, validate, commit)

## Tech stack

| Layer | Tools |
| --- | --- |
| Backend | Python 3.10+, Flask, Flask-CORS |
| Frontend | HTML, CSS, vanilla JavaScript (single page) |
| Crypto | SHA-256, Merkle trees, proof of work |
| Storage | JSON files (`ledger.json`, `suppliers.json`, `audit.json`) |
| Permissioned ledger | Hyperledger Fabric 2.5, Go chaincode (optional) |

## Project structure

```
<repo-root>/
├── app.py                 # Flask API + blockchain logic
├── frontend/index.html    # Dashboard UI
├── tests/test_blockchain.py
├── fabric/                # Optional Hyperledger Fabric extension
│   ├── README.md
│   └── chaincode/erm/     # Go chaincode
├── requirements.txt
├── START_ERM.bat          # One-click launcher (Windows)
└── README.md
```

## Getting started

### Windows (one click)

Double-click `START_ERM.bat`. It creates a virtual environment, installs dependencies, and opens the app.

### Manual (any OS)

```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd <repo-name>

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. Sample ledger data is generated on first run.

## Running tests

```bash
python -m unittest discover -s tests -v
```

Covers deterministic hashing, Merkle proofs, valid-chain verification, and detection of transaction and link tampering.

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service status |
| GET | `/api/dashboard` | Metrics from persisted data |
| GET | `/api/chain` | Full ledger and verification |
| GET / POST | `/api/transactions` | List or append transactions |
| GET / POST | `/api/suppliers` | List or add suppliers |
| GET / POST | `/api/verify` | Verify the primary ledger |
| POST | `/api/lab/sessions` | Create isolated lab snapshot |
| GET | `/api/lab/sessions/{id}` | Inspect lab snapshot |
| POST | `/api/lab/sessions/{id}/tamper` | Apply controlled change to lab copy |
| POST | `/api/lab/sessions/{id}/verify` | Verify lab copy |
| POST | `/api/lab/sessions/{id}/reset` | Restore lab copy |
| POST | `/api/simulation/run` | Generate and mine an isolated chain |
| GET | `/api/simulation/{id}` | Retrieve a simulation |
| GET | `/api/audit` | Recent audit entries |
| GET | `/api/ledger/blocks/{block}/transactions/{tx}/proof` | Merkle proof for a transaction |
| GET | `/api/export/verification` | Export verification report (JSON) |
| POST | `/api/reset` | Reset demo ledger to sample data |

## How hashing works

Block hash = SHA-256 of canonical JSON (sorted keys, compact separators, UTF-8) over `index`, `version`, `timestamp`, `previous_hash`, `transactions`, `merkle_root`, `nonce`, `difficulty`, `metadata`. Merkle parents hash the concatenated bytes of two children; an odd last node is duplicated.

## Hyperledger Fabric extension

`fabric/` holds Go chaincode (`CreateRecord`, `ReadRecord`, `UpdateStatus`, `RecordExists`, `GetAllRecords`) and steps to deploy it on the official Fabric test network. The **Fabric cloud lab** screen in the UI is a visual simulation only. It does not connect to a live network. See [`fabric/README.md`](fabric/README.md).

## Limitations

- Single server, no distributed consensus
- No authentication or access control
- No transaction signatures (Ed25519 planned)
- JSON file storage, not safe for concurrent production use
- Tampering lab lives in memory and resets on restart
- Do not use for real financial or confidential data

## Future work

Transaction signing, user roles and authentication, PostgreSQL storage, multi-node consensus, live Fabric gateway integration.

## License

Add a license of your choice (MIT is common for student projects).

## Author

**Aryan Joshi**, B.Tech Computer Science Engineering (Cybersecurity & Blockchain)
