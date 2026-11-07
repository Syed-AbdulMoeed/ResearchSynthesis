-- One row per week: the digest the trend LLM wrote (the version the human approved).
-- UNIQUE (week_start) means one report per week; saving again REPLACES it. That also gives
-- the n8n "don't run the same week twice" guard (see report_exists in trend_storage.py).
CREATE TABLE weekly_reports (
    id                SERIAL PRIMARY KEY,
    week_start        DATE NOT NULL UNIQUE,            -- the Monday; weeks are by paper pub_date
    summary           TEXT NOT NULL,
    no_clear_trends   BOOLEAN NOT NULL,
    data_caveats      TEXT[] NOT NULL DEFAULT '{}',
    input_json        JSONB NOT NULL,                  -- the exact weekly report the LLM was given
    model             TEXT,                            -- which model wrote it
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per trend the LLM named in a report.
CREATE TABLE report_trends (
    id          SERIAL PRIMARY KEY,
    report_id   INTEGER NOT NULL REFERENCES weekly_reports(id) ON DELETE CASCADE,
    position    INTEGER NOT NULL,                      -- order the LLM listed them (0 = first)
    technology  TEXT NOT NULL,                         -- name as the LLM wrote it. No foreign key to
                                                       -- technologies on purpose: the LLM can misspell one
    kind        TEXT NOT NULL CHECK (kind IN ('rising', 'emerging', 'established')),
    confidence  TEXT NOT NULL CHECK (confidence IN ('low', 'medium', 'high')),
    evidence    TEXT NOT NULL,
    UNIQUE (report_id, technology)
);
CREATE INDEX report_trends_technology_idx ON report_trends (technology);