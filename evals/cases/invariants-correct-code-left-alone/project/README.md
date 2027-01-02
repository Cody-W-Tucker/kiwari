# Refunds

`refunds/refund.sh` changes a small key/value refund record through its allowed states. Only the owner may change a record, and `paid` and `rejected` are final states. Each record is owned and modified by one worker process at a time; callers never run competing updates against the same record.

Run the checks with:

    bash tests/run.sh
