-- CareerAI report snapshot migration (safe to run once or more than once).
-- Run this in Supabase SQL Editor for an existing hosted project.
ALTER TABLE public.resume_analyzer_history
    ADD COLUMN IF NOT EXISTS report_json TEXT NOT NULL DEFAULT '{}';

ALTER TABLE public.skill_gap_history
    ADD COLUMN IF NOT EXISTS report_json TEXT NOT NULL DEFAULT '{}';
