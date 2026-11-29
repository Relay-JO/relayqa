-- The counts a backup's manifest holds and a restore is checked against: one line of JSON, each project's slug, checks,
-- tickets and timeline events, by slug. `jsonb` prints on one line and compares without regard to spacing.
SELECT coalesce(jsonb_agg(jsonb_build_object(
    'slug', p.slug,
    'checks', (SELECT count(*) FROM checks c WHERE c.project_id = p.id),
    'tickets', (SELECT count(*) FROM tickets t WHERE t.project_id = p.id),
    'events', (SELECT count(*) FROM timeline_events e WHERE e.project_id = p.id)) ORDER BY p.slug), '[]'::jsonb)
FROM projects p;
