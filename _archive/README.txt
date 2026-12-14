Archived databases live here (ignored by Git via *.db).

oxycarebd-root-legacy.db — the old project-root SQLite DB (7 tables, no
plans.price_usd). It held only the bootstrap admin and the 3 seeded plans.
The live database is backend/oxycarebd.db (absolute path in config.py).
Do not point the app at the archived file except for migration tests.
