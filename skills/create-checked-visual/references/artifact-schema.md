# Artifact schemas

## Roadmap

Call `create_visual` with:

```json
{
  "visual_type": "roadmap",
  "spec": {
    "title": "Platform launch",
    "start_date": "2026-09-01",
    "end_date": "2027-02-28",
    "timezone": "America/Los_Angeles",
    "scale": "month",
    "tracks": [{"id": "product", "label": "Product"}],
    "items": [
      {
        "id": "beta",
        "title": "Private beta",
        "track": "product",
        "start_date": "2026-10-01",
        "end_date": "2026-11-15",
        "status": "planned",
        "depends_on": []
      }
    ],
    "milestones": [{"id": "launch", "title": "Launch", "date": "2027-01-20"}],
    "overlays": []
  }
}
```

Roadmap statuses are `planned`, `active`, `at-risk`, `complete`, or `tentative`.
Item and track IDs must be unique. Dependencies must reference item IDs and may
not form a cycle. `overlays` is reserved for regional holidays and optional
cultural calendar layers; do not invent overlay classifications.

## Weekly calendar

Call `create_visual` with `visual_type` set to `weekly-calendar`:

```json
{
  "title": "Weekly class schedule",
  "timezone": "America/Chicago",
  "display_days": ["monday", "tuesday", "wednesday", "thursday", "friday"],
  "start_time": "09:30",
  "end_time": "17:00",
  "events": [
    {
      "id": "graph-theory",
      "title": "Graph Theory",
      "days": ["monday", "wednesday", "friday"],
      "start_time": "10:00",
      "end_time": "10:50",
      "category": "graph-theory"
    }
  ]
}
```

Times use 24-hour `HH:MM`. `display_days` controls the columns and defaults to
Monday–Friday; an event on a day outside that list is rejected rather than
silently hidden. Reuse one event with several `days` for a recurring class.
Use separate event IDs when the same subject meets at different times. Overlaps
are reported as `TIME_CONFLICT` warnings and drawn side by side.

## Travel itinerary

Call `create_visual` with `visual_type` set to `travel-itinerary` and the
following object as the `spec` argument:

```json
{
  "title": "Japan · March 5–15",
  "start_date": "2027-03-05",
  "end_date": "2027-03-15",
  "timezone": "Asia/Tokyo",
  "stays": [
    {
      "label": "Shinjuku Hotel",
      "location": "Tokyo",
      "check_in": "2027-03-05",
      "check_out": "2027-03-08",
      "status": "booked"
    }
  ],
  "events": [
    {
      "title": "Tsukiji",
      "date": "2027-03-06",
      "period": "am",
      "location": "Tokyo",
      "status": "planned"
    }
  ],
  "travel": [
    {
      "label": "Shinkansen",
      "date": "2027-03-08",
      "from": "Tokyo",
      "to": "Kyoto",
      "departure": "09:00",
      "arrival": "11:15",
      "status": "booked"
    }
  ],
  "free_periods": [
    {"date": "2027-03-07", "period": "evening", "label": "Free"}
  ]
}
```

## Rules

- Dates use ISO `YYYY-MM-DD` and are inclusive at the trip level.
- Hotel `check_out` is exclusive: a March 5–8 stay covers the nights of March
  5, 6, and 7.
- `period` is `am`, `pm`, or `evening`.
- `status` is `booked`, `planned`, or `tentative`.
- Keep missing optional facts absent rather than inventing placeholders.
- A free period is intentional whitespace. Do not report it as missing activity.

The tool rejects trips longer than 21 days because the current fixed calendar
layout becomes unreadable.
