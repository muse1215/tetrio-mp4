# Modal free-credit conversion prototype (untested, not deployed)

Modal Starter: $0/month + $30/month recurring compute credits (official pricing,
checked 2026-12-12). CPU $0.0000131/core-second (~$0.047/core-hour; a core is
2 vCPU), memory $0.00000222/GiB-second, egress 1 TiB/month free then $0.04/GiB.
GPU use requires a valid payment method; CPU-only is the free path here.

Estimate: 8 vCPU (4 cores) + 8 GiB for 4 minutes costs about $0.014, so the
$30 credit covers roughly 2,000 such conversions/month before egress. Actual
speed vs Mac (~1.0x, 8 parallel) is unmeasured until deployed.

Deploy needs the owner's Modal account (`modal setup`), then
`modal deploy server/modal/app.py`. Before publicizing: set workspace spend
alerts/limits, add Turnstile + per-IP rate limiting in front, verify the
tetrio-mp4 CLI output flag, and cap replay size/duration (done: 20 MB, 1
container). When credits run out, conversion must stop, not bill: confirm the
workspace behavior without a payment method first.
