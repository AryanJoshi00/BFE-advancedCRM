# Hyperledger Fabric extension for ERM

This folder adds a real Hyperledger Fabric chaincode implementation and a repeatable local multi-organization network deployment recipe. The existing Flask SHA-256 chain remains the lightweight educational demo; Fabric is a separate permissioned-ledger backend and does not become active merely by opening the current Flask app.

## What the Fabric extension contains

- Go chaincode for creating, reading, checking, listing, and updating the status of business records.
- A two-organization Fabric test-network deployment recipe (Org1 + Org2, peer nodes, orderer, channel `mychannel`).
- Cloud deployment guidance for running the Fabric network on cloud VMs/containers.
- The main ERM UI's cloud lab is a visual simulation only. It does not provision cloud resources or claim transactions were committed to a real remote Fabric network.

## Prerequisites

Use Linux, macOS, or WSL2 on Windows. Install Docker Desktop with WSL2 integration enabled, Git, and curl. Fabric's official sample network uses Docker containers. The commands below fetch the official Fabric samples and binaries from Hyperledger's installation script.

## Start a real local Fabric test network

From this folder in a WSL2/Linux terminal:

```bash
curl -sSLO https://raw.githubusercontent.com/hyperledger/fabric/main/scripts/install-fabric.sh
chmod +x install-fabric.sh
./install-fabric.sh --fabric-version 2.5.12 --ca-version 1.5.15
cd fabric-samples/test-network
./network.sh down
./network.sh up createChannel -ca -c mychannel
```

Deploy the ERM chaincode from this project (copy this project folder into `fabric-samples/chaincode/erm` first):

```bash
cp -r /path/to/ERM_Advanced/fabric/chaincode/erm ../chaincode/erm
./network.sh deployCC -ccn erm -ccp ../chaincode/erm -ccl go -c mychannel
```

If your Fabric sample version uses a different supported version, use the matching version documented by the official Fabric samples. Keep the `fabric-samples` checkout and Fabric binaries on compatible versions.

## Invoke chaincode

After network startup, use the environment setup commands from the official `fabric-samples/test-network/README.md` to select Org1's peer CLI environment. Example invocation after setting `CORE_PEER_*`, `FABRIC_CFG_PATH`, and `PATH` as described there:

```bash
peer chaincode invoke -o localhost:7050 --ordererTLSHostnameOverride orderer.example.com --tls --cafile "$ORDERER_CA" -C mychannel -n erm --peerAddresses localhost:7051 --tlsRootCertFiles "$PEER0_ORG1_CA" --peerAddresses localhost:9051 --tlsRootCertFiles "$PEER0_ORG2_CA" -c '{"function":"CreateRecord","Args":["PO-1001","Purchase Order","Demo Supplier", "1250.50","Created","Educational demonstration"]}'
peer chaincode query -C mychannel -n erm -c '{"function":"ReadRecord","Args":["PO-1001"]}'
```

For exact peer environment variables and certificate paths, follow the installed version's `fabric-samples/test-network/README.md`; they vary slightly across sample versions.

## Cloud demonstration

For an actual cloud deployment, provision at least two Linux VMs or a supported Kubernetes/container platform, install Docker, configure private networking and TLS, and deploy Fabric peers/orderer/CA with persistent volumes and backups. Restrict peer/orderer ports to the private network, configure MSP identities and endorsement policies, and never expose administrative credentials publicly. Then point a secured API service at the peer gateway. The browser should call the API, not connect directly to Fabric peers.

The built-in ERM cloud lab is a front-end simulation to demonstrate organization/peer topology, endorsement, ordering, and commit states without cloud credentials. It is not a live cloud deployment. Do not use this educational configuration for production or confidential business records.
