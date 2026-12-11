ALTER TABLE alignment_checks
    ADD COLUMN warped_corners text[] NOT NULL DEFAULT '{}';

ALTER TABLE redraw_tickets
    ADD COLUMN pending_corners text[] NOT NULL DEFAULT '{}',
    ADD COLUMN resolved_corners text[] NOT NULL DEFAULT '{}',
    ADD COLUMN current_corner text CHECK (current_corner IN ('nw','ne','sw','se')),
    ADD COLUMN next_corner text CHECK (next_corner IN ('nw','ne','sw','se'));

-- A pass lifts one corner: the first pending corner is the current assignment,
-- the second is held for the next pass.  The check makes the two stay in step
-- with the ordered plan.
ALTER TABLE redraw_tickets
    ADD CONSTRAINT redraw_ticket_corner_plan CHECK (
        (pending_corners = '{}' AND current_corner IS NULL AND next_corner IS NULL)
        OR (cardinality(pending_corners) = 1 AND current_corner = pending_corners[1] AND next_corner IS NULL)
        OR (cardinality(pending_corners) >= 2 AND current_corner = pending_corners[1]
            AND next_corner = pending_corners[2])
    );
