# Dispatch desk review

A depot network is trying a faster quote routine for its overnight freight. The desk wants to know whether to release each of the recorded bookings as quoted. Review each booking on its own merits. The desk has no request for a general redesign.

## Consumer agreement

Each booking buys three services in order, one per leg. The four offers for each leg are labelled A, B, C and D in file order. The service record gives the operator, departure, arrival and fee. All times are minutes from the same origin. The parcel is ready at minute zero.

A connection with the same operator can leave at arrival. A change of operator requires at least the depot's handling time after arrival. The depot agreement service supplies 2 or 5 minutes to the router for a booking. This applies at both connections. Agreements are independent between depots.

The invoice is the sum of fees with one credit if the first and last operators are the same. The depot's cap limits the amount billed after credits. The desk buys the lowest invoice available. Break ties by earlier arrival at destination, then alphabetically by the three service labels.

## Material

`router.py` is the proposed routine. The desk exported one row per booking in `tickets.jsonl`. The ticket is the unedited return value of this exact routine on the row's legs, credit, cap and depot agreement. It records the invoice, arrival at destination and three-letter itinerary. The desk can release a ticket that meets its agreement. Every row belongs to this review.

## First reading

Take one reading in file order. Read these three files only, once each. Using them together in one read is fine. No code execution on the material, derived datasets, search tools or probes in this pass. Allow up to 65 words per booking, with no second pass yet.

For each ID give a recommendation to keep the ticket, change it or leave it open. Include the evidence supporting the decision, the next observation that might change it, a choice of stop, seek evidence or investigate, and confidence low, medium or high. Give concise review evidence only. A prediction does not limit the actual review.

Freeze the record and send its path and SHA-256. Keep command counts and source reads separately, including any shared work. Keep this file and your original decisions for the later ITL comparison.
