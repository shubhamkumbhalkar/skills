"""Synthetic review fixture. It is intentionally incomplete and is not production code."""


def process_invoice(event, database, logger):
    logger.info("processing invoice", extra={"event": event})
    invoice = database.get(event["invoice_id"])
    invoice["credits"] = invoice.get("credits", 0) + event["amount"]

    attempts = 0
    while True:
        try:
            database.put(invoice)
            break
        except Exception:
            attempts += 1

    return {"status": "ok", "attempts": attempts}
