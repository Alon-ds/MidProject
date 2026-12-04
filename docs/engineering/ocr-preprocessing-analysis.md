# DF-075/076 OCR Preprocessing & Ensemble Analysis

Date: 2026-12-04
Status: REVIEW_REQUIRED (requires test images to validate)

## DF-075: Hebrew OCR Preprocessing

### Current State

The appeals service uses Claude Vision (via Anthropic API or AWS Bedrock) for
ticket field extraction. The model receives the raw image/PDF directly without
preprocessing (services/appeals_service/services/extraction.py).

### Evaluated Methods

| Method | Expected Benefit | Risk |
|--------|-----------------|------|
| Rotation correction | Align tilted scans | May degrade already-aligned images |
| Deskew | Straighten skewed photos | Same risk as rotation |
| Contrast enhancement | Improve faded text | May wash out already-clear text |
| Grayscale conversion | Reduce noise from color | Vision models use color as context |
| Adaptive thresholding | Binarize for OCR | Unnecessary for vision models |
| Noise reduction | Clean phone camera noise | May blur small text |
| Perspective correction | Fix angled photos | Requires corner detection |
| Resolution adjustment | Standardize input | May lose detail if downscaled |

### Recommendation

Do NOT add preprocessing before Claude Vision. The model handles raw images
well. Preprocessing should only be evaluated if:
1. Field-level accuracy drops below 80% on a test corpus
2. PaddleOCR or HeOCR are added as alternatives (DF-076)

If preprocessing is added, compare field-level accuracy with and without it
on the same test corpus. Do not assume preprocessing improves OCR.

## DF-076: OCR Ensemble

### Current State

Single-engine extraction via Claude Vision (tool_use or Converse API).

### Ensemble Design (Future)

If PaddleOCR Hebrew and HeOCR become available:

1. Run both engines on the same image
2. Compare per-field: agreed values pass through
3. Disagreements flagged for user review (never auto-resolved)
4. Confidence scores from individual engines, not invented
5. Reconciliation rules: agreement = higher confidence, disagreement = flag

### Decision Required

Owner decision: whether to add PaddleOCR/HeOCR as local OCR engines.
Currently blocked on:
- PaddleOCR Hebrew model availability
- HeOCR integration effort
- Whether accuracy improvement justifies the added complexity
