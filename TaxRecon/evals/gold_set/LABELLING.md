# TaxRecon engine gold set — labelling guide (plan 05 §18.2, task P0-05)

Each line of `gold-v0.jsonl` is one JSON object:

```jsonc
{
  "name": "short-slug",              // unique, stable
  "register": [                      // purchase-register rows (buyer's side)
    {
      "line_id": "r1",              // unique within the case
      "gstin": "27AAAPZ1234C1ZV",   // supplier GSTIN as parsed
      "invoice_no": "INV-1",        // raw invoice number text
      "invoice_date": "2026-04-05", // ISO
      "taxable_paise": 100000,      // integer paise, never floats
      "total_paise": 118000,        // integer paise
      "doc_type": "invoice"         // invoice | credit_note | debit_note
    }
  ],
  "gstr2b": [ { ...same shape, line_id "b1"... } ],
  "expected_pairs": [               // ground truth for the matcher
    { "register": "r1", "gstr2b": "b1" }
  ]
}
```

Labelling rules:

1. `expected_pairs` lists what a **correct** engine must output: same bucket on
   both sides with the same counterpart. A register row with no 2B row must be
   absent from `expected_pairs` (engine should put it in `open`); a 2B row with
   no register row absent too (`missing`).
2. Include the hard cases deliberately: invoice-number variants (separators,
   FY prefixes/suffixes, `INV`/`BILL` noise tokens), rounding differences up to
   ₹1, tax-head mismatches (same total, different taxable/IGST split),
   amendments, credit notes vs invoices, duplicate lines, GSTIN typos
   (same PAN), and near-duplicate amounts on the same supplier.
3. Amounts are integer **paise**. ₹118.00 is `118000`.
4. Dates are ISO `YYYY-MM-DD`. Keep dates within the filing period ±1 month
   unless the case is specifically about the date window.
5. GSTINs must be structurally valid (15 chars, valid state code, correct check
   digit) unless the case tests invalid-GSTIN handling.
6. Never use real supplier names, GSTINs or invoice numbers; synthetic only.
7. Every change to labels ships with the eval run that shows the gates still
   pass (precision ≥ 99.5%, false-match = 0, recall ≥ 97%).
