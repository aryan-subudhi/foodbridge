# FoodBridge

**Constraint-Aware Surplus Food Redistribution & NGO Matching Platform**

FoodBridge connects institutional food donors (restaurants, bakeries, cloud kitchens, and caterers) with verified NGOs and community shelters to redistribute surplus prepared meals before spoilage. Built as a lightweight Django monolith, the platform combines FSSAI hygiene self-declarations, deterministic constraint filtering, explainable multi-criteria ranking, and concurrency-safe pickup workflows.

---

## Core Capabilities

### 1. Two-Stage Explainable Recommendation Engine
Rather than treating NGO matching as an opaque black box, FoodBridge evaluates every `(FoodDonation, NGO)` pair through a transparent two-stage pipeline (`core/services/matcher.py`):

* **Stage 1 — Hard Eligibility Filtering:** Immediately eliminates infeasible matches before scoring:
  * Expired listings (`collection_deadline` passed) or listings missing mandatory FSSAI hygiene attestation.
  * Dietary incompatibilities (e.g., `NON_VEG` donations are strictly excluded from `VEG_ONLY` NGOs).
  * Capacity overflows (`servings_count > max_servings_capacity`).
  * Operating-window violations, calculated by adding Haversine distance (`core/services/geo.py`) with an urban road-routing factor to estimate arrival time against the NGO's pickup hours.
* **Stage 2 — Weighted Multi-Criteria Scoring:** Ranks all eligible candidates on a normalized `0–100` scale using four operational factors:
  $$\text{Score} = 0.30D + 0.30C + 0.25T + 0.15F$$
  * **$D$ (Distance — 30%):** Proximity between donor and NGO coordinates.
  * **$C$ (Capacity Utilization — 30%):** How efficiently the batch fills the NGO's serving capacity without overflow.
  * **$T$ (Time Urgency — 25%):** Prioritizes batches closer to their collection deadline.
  * **$F$ (Food & Storage Compatibility — 15%):** Alignment between storage condition (`HOT`, `CHILLED`, `AMBIENT`) and NGO handling preferences.
* **Plain-English Audit Trail:** Every recommendation generates a human-readable explanation string (e.g., *"1.8 km away • Fits 75% of capacity • Urgent pickup window"*) and snapshots the score at request time.

### 2. Race-Condition-Safe Pickup State Machine
Food batches follow a strict lifecycle:
`AVAILABLE` $\rightarrow$ `REQUESTED` $\rightarrow$ `CONFIRMED` $\rightarrow$ `COLLECTED` *(with automatic `EXPIRED` and `CANCELLED` transitions)*.

When a donor confirms an NGO's pickup request, `transaction.atomic()` locks the donation row, marks the selected request as `CONFIRMED`, and automatically marks any competing pending requests as `DECLINED`—preventing double-booking when multiple NGOs request the same batch simultaneously.

### 3. Verified Impact Analytics
The `/impact/` dashboard renders real-time breakdown charts via **Chart.js**, strictly separating physically confirmed **`COLLECTED`** servings from `Reserved`, `Available`, and `Expired` batches so social-impact metrics reflect verified handoffs rather than uncollected pledges.

---

## Tech Stack

* **Backend:** Python 3, Django 5
* **Database:** SQLite (with atomic row locking and automated expiry checks)
* **Frontend:** Django Templates, Bootstrap 5, Chart.js
* **Production Server:** Gunicorn, WhiteNoise (static asset compression & serving)

---

## Project Structure

```text
foodbridge/
├── foodbridge_project/       # Django project settings, root URLs, and WSGI entrypoint
├── core/
│   ├── management/commands/  # Custom `seed_data` command for Bengaluru demo data
│   ├── migrations/           # Database schema migrations
│   ├── services/
│   │   ├── geo.py            # Haversine distance & urban travel time estimation
│   │   └── matcher.py        # Two-stage eligibility filter & weighted ranking engine
│   ├── templates/core/       # Bootstrap 5 UI (Home, Dashboards, Forms, Impact)
│   ├── admin.py              # Admin configuration for Organizations, Donations & Requests
│   ├── forms.py              # Validation forms including FSSAI safety attestation
│   ├── models.py             # Organization, FoodDonation, and PickupRequest schemas
│   └── views.py              # Role-based views & atomic pickup state transitions
├── tests/
│   └── test_matcher.py       # Unit tests for dietary filters, expiry & operating hours
├── manage.py
└── requirements.txt
