# Detailed results

Measured on the deduplicated test split of 2,576 tickets, unless a section says otherwise. The classification and
model comparison tables come from `backend/artifacts/metrics.json`, written by `ml/src/evaluate.py`.

## Category classification (4 classes)

- **Overall Test Accuracy:** **69.37%** (vs **66.38%** majority-class baseline)
- **Overall Macro F1:** **0.5883** (vs **0.1995** majority-class baseline)
- **Macro Precision:** 0.5771 | **Macro Recall:** 0.6047

| Category | Precision | Recall | F1 Score | Support (Test) |
|---|:---:|:---:|:---:|:---:|
| **Technical** | 0.8278 | 0.7591 | **0.7919** | 1,710 |
| **Billing and Payments** | 0.7025 | 0.7054 | **0.7039** | 241 |
| **Customer Service** | 0.4332 | 0.5306 | **0.4770** | 507 |
| **Returns and Exchanges** | 0.3448 | 0.4237 | **0.3802** | 118 |

### Category Confusion Matrix

Rows denote true labels; columns denote predicted labels:

| True \ Pred | Billing & Payments | Customer Service | Returns & Exchanges | Technical | Total |
|---|:---:|:---:|:---:|:---:|:---:|
| **Billing and Payments** | **170** | 30 | 7 | 34 | 241 |
| **Customer Service** | 21 | **269** | 17 | 200 | 507 |
| **Returns and Exchanges** | 6 | 26 | **50** | 36 | 118 |
| **Technical** | 45 | 296 | 71 | **1,298** | 1,710 |

## Urgency classification (3 classes)

- **Overall Test Accuracy:** **54.74%** (vs **41.61%** majority-class baseline)
- **Overall Macro F1:** **0.5314** (vs **0.1959** majority-class baseline)
- **Macro Precision:** 0.5285 | **Macro Recall:** 0.5380

| Urgency | Precision | Recall | F1 Score | Support (Test) |
|---|:---:|:---:|:---:|:---:|
| **High** | 0.6075 | 0.5925 | **0.5999** | 1,011 |
| **Medium** | 0.5759 | 0.5308 | **0.5524** | 1,072 |
| **Low** | 0.4020 | 0.4909 | **0.4420** | 493 |

### Urgency Confusion Matrix

Rows denote true labels; columns denote predicted labels:

| True \ Pred | High | Medium | Low | Total |
|---|:---:|:---:|:---:|:---:|
| **High** | **599** | 266 | 146 | 1,011 |
| **Medium** | 289 | **569** | 214 | 1,072 |
| **Low** | 98 | 153 | **242** | 493 |

## Model comparison (category)

| Model | Accuracy | Macro precision | Macro recall | Macro F1 |
|---|:---:|:---:|:---:|:---:|
| TF-IDF + Logistic Regression (used) | 69.37% | 0.5771 | 0.6047 | 0.5883 |
| TF-IDF + Linear SVM | 74.15% | 0.7440 | 0.4865 | 0.5321 |
| MiniLM + Linear SVM | 72.52% | 0.7163 | 0.4420 | 0.4701 |
| TF-IDF + Naive Bayes | 68.59% | 0.7589 | 0.4455 | 0.4686 |
| MiniLM + Logistic Regression | 53.84% | 0.4620 | 0.5261 | 0.4583 |
| Always "Technical" (baseline) | 66.38% | 0.1660 | 0.2500 | 0.1995 |

Linear SVM has the best accuracy, but mostly by predicting the largest class: it finds only 12.7% of
Returns and Exchanges tickets and 22.5% of Customer Service tickets. Logistic Regression finds 42.4%
and 53.1%, and has the best macro F1, so it is the one in use.

Urgency was only evaluated for the model in use. Older versions of this table listed urgency scores for the
other models, but those urgency models are not in the repo, so the scores cannot be checked and were removed.

## Human review rule

A ticket is sent to review when category confidence is below 0.50 or urgency confidence is below 0.45.
On the test split:

| Group | Tickets | Category accuracy | Category macro F1 | Urgency accuracy | Urgency macro F1 |
|---|:---:|:---:|:---:|:---:|:---:|
| Not flagged | 2,004 (77.8%) | 73.85% | 0.6297 | 57.44% | 0.5557 |
| Flagged for review | 572 (22.2%) | 53.67% | 0.4756 | 45.28% | 0.4416 |

## The confidence scores are too high

| Predictions with confidence 0.70 to 0.90 | Average confidence | Actual accuracy | Gap |
|---|:---:|:---:|:---:|
| Category | 80.36% | 72.76% | 7.6 points |
| Urgency | 78.83% | 64.73% | 14.1 points |

The scores are useful for ranking tickets, not as true probabilities.

## Similar-ticket search

On the validation split, 68.05% of tickets have a training ticket with cosine similarity of at least 0.40, and
88.42% of those share its category. The dataset is synthetic and repeats its phrasing, so real tickets would
probably match less often and need new thresholds.

## Known data and model problems

- **Label errors.** `TCK-27513` is labelled Billing and Payments, but asks about encrypting medical records; the
  model says Customer Service with 0.92 confidence. `TCK-29058` has the same label, but asks about analytics
  integrations for QuickBooks; the model says Technical with 0.44 confidence.
- **Sentiment misreads complaints.** For *"My payment was double charged for order ORD-9921. Please refund
  immediately!"* VADER returns a positive score (+0.2003), because "please" counts as positive and "refund" is not
  in its word list.
- **Short tickets.** Messages under about 15 words give the model little to work with.
