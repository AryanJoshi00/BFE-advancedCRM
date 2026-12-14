package main

import (
    "encoding/json"
    "fmt"
    "time"

    "github.com/hyperledger/fabric-contract-api-go/contractapi"
)

type Record struct {
    ID string `json:"id"`
    RecordType string `json:"recordType"`
    Supplier string `json:"supplier"`
    Amount float64 `json:"amount"`
    Status string `json:"status"`
    Description string `json:"description"`
    CreatedAt string `json:"createdAt"`
    CreatedBy string `json:"createdBy"`
}

type ERMContract struct { contractapi.Contract }

func (c *ERMContract) CreateRecord(ctx contractapi.TransactionContextInterface, id, recordType, supplier, amountText, status, description string) error {
    exists, err := c.RecordExists(ctx, id); if err != nil { return err }; if exists { return fmt.Errorf("record %s already exists", id) }
    var amount float64
    if _, err := fmt.Sscanf(amountText, "%f", &amount); err != nil || amount < 0 { return fmt.Errorf("amount must be a non-negative number") }
    clientID, err := ctx.GetClientIdentity().GetID(); if err != nil { return err }
    record := Record{ID:id, RecordType:recordType, Supplier:supplier, Amount:amount, Status:status, Description:description, CreatedAt:time.Now().UTC().Format(time.RFC3339Nano), CreatedBy:clientID}
    data, err := json.Marshal(record); if err != nil { return err }
    return ctx.GetStub().PutState(id, data)
}

func (c *ERMContract) ReadRecord(ctx contractapi.TransactionContextInterface, id string) (*Record, error) {
    data, err := ctx.GetStub().GetState(id); if err != nil { return nil, fmt.Errorf("failed to read record: %w", err) }; if data == nil { return nil, fmt.Errorf("record %s does not exist", id) }
    var record Record; if err := json.Unmarshal(data, &record); err != nil { return nil, err }; return &record, nil
}

func (c *ERMContract) UpdateStatus(ctx contractapi.TransactionContextInterface, id, status string) error {
    record, err := c.ReadRecord(ctx, id); if err != nil { return err }; record.Status = status
    data, err := json.Marshal(record); if err != nil { return err }; return ctx.GetStub().PutState(id, data)
}

func (c *ERMContract) RecordExists(ctx contractapi.TransactionContextInterface, id string) (bool, error) {
    data, err := ctx.GetStub().GetState(id); if err != nil { return false, err }; return data != nil, nil
}

func (c *ERMContract) GetAllRecords(ctx contractapi.TransactionContextInterface) ([]*Record, error) {
    iter, err := ctx.GetStub().GetStateByRange("", ""); if err != nil { return nil, err }; defer iter.Close()
    records := make([]*Record, 0)
    for iter.HasNext() { item, err := iter.Next(); if err != nil { return nil, err }; var r Record; if err := json.Unmarshal(item.Value, &r); err != nil { continue }; records = append(records, &r) }
    return records, nil
}

func main() { cc, err := contractapi.NewChaincode(&ERMContract{}); if err != nil { panic(err) }; if err := cc.Start(); err != nil { panic(err) } }
