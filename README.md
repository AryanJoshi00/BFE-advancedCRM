# ERM Secured Business Records

A monochromatic enterprise ledger prototype for the Blockchain for Enterprise subject.

## Implemented capabilities

1. Responsive monochromatic enterprise interface with dashboard, transaction management, supplier registry, block explorer, verification, tampering laboratory, proof of work simulation, and audit trail.
2. SHA 256 canonical hashing of immutable block fields.
3. Deterministic genesis block.
4. Transaction Merkle roots and Merkle proof endpoints.
5. Configurable proof of work in the isolated simulation, with a bounded difficulty from zero to three for the interface and up to four in the backend.
6. Chain verification covering block hash, previous hash, Merkle root, genesis configuration, and proof of work.
7. Isolated tampering sessions with reset from the original snapshot.
8. Measured mining attempts and elapsed time.
9. JSON persistence for ledger and suppliers.
10. Local audit records for significant operations.
11. JSON verification report export.

## Technology

Python 3.10 or later, Flask, Flask CORS, HTML, CSS, JavaScript, SHA 256, JSON persistence.

The project intentionally retains Flask rather than forcing a framework migration before the core blockchain behaviour is verified. JSON persistence is suitable for a classroom prototype, not a high concurrency production system.

## Run on Windows

1. Extract the project.
2. Open the folder in Visual Studio Code.
3. Open a terminal in the project root.
4. Create a virtual environment:

   `python -m venv .venv`

5. Activate it:

   `.venv\Scripts\activate`

6. Install dependencies:

   `pip install -r requirements.txt`

7. Start the server:

   `python app.py`

8. Open `http://127.0.0.1:5000`.

## Run tests

`python -m unittest discover -s tests -v`

## API endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service status |
| GET | `/api/dashboard` | Metrics calculated from persisted data |
| GET | `/api/chain` | Full ledger and verification |
| GET | `/api/transactions` | Business transactions |
| POST | `/api/transactions` | Append a transaction |
| GET | `/api/suppliers` | Supplier registry |
| POST | `/api/suppliers` | Add a supplier |
| GET or POST | `/api/verify` | Verify the primary ledger |
| POST | `/api/lab/sessions` | Create isolated lab snapshot |
| GET | `/api/lab/sessions/{id}` | Inspect lab snapshot |
| POST | `/api/lab/sessions/{id}/tamper` | Execute controlled change on lab copy |
| POST | `/api/lab/sessions/{id}/verify` | Verify lab copy |
| POST | `/api/lab/sessions/{id}/reset` | Restore lab copy |
| POST | `/api/simulation/run` | Generate and mine an isolated chain |
| GET | `/api/simulation/{id}` | Retrieve simulation |
| GET | `/api/audit` | Recent audit entries |
| GET | `/api/ledger/blocks/{block_index}/transactions/{tx_index}/proof` | Generate and verify a transaction Merkle proof |
| GET | `/api/export/verification` | Export verification JSON |
| POST | `/api/reset` | Reset demo ledger to sample records |

## Hash specification

The block hash is SHA 256 over canonical JSON containing `index`, `version`, `timestamp`, `previous_hash`, `transactions`, `merkle_root`, `nonce`, `difficulty`, and `metadata`. Canonical JSON uses sorted keys, compact separators, UTF 8 encoding, and no ASCII escaping. The `hash` field and measured `mining` metadata are excluded from the block hash.

Transaction leaf hashes are SHA 256 of the same canonical JSON encoding. Merkle parent hashes are SHA 256 of the concatenated binary bytes of the left and right child hashes. When a level has an odd number of nodes, its final node is duplicated.

## Important limitations

This is an educational single server prototype, not a decentralised blockchain network. It does not yet implement user authentication, production access control, distributed consensus, Ed25519 transaction signatures, a PostgreSQL database, or an independently protected audit log. The tampering laboratory is isolated in process memory and is not durable across server restarts. Proof of work demonstrates nonce search, not a production consensus protocol. Do not store confidential commercial data or use this prototype for real financial operations.

## Hyperledger Fabric and cloud simulation

An optional Fabric extension is included under `fabric/`. It contains Go chaincode for enterprise records and instructions for deploying it to the official Hyperledger Fabric test network. The **Fabric cloud lab** screen in the UI is an explicit visual simulation of proposal, endorsement, ordering, validation, and commit; it does not deploy resources to a cloud account or connect to a live Fabric network. See `fabric/README.md` for prerequisites, test-network commands, and cloud deployment guidance.
