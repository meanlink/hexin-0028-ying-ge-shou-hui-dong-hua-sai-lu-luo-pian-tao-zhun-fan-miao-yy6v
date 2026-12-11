CREATE TABLE shots (
    code text PRIMARY KEY,
    label text NOT NULL,
    max_adjustment_px double precision NOT NULL CHECK (max_adjustment_px BETWEEN 0.5 AND 15),
    reference_state text NOT NULL DEFAULT 'collecting' CHECK (reference_state IN ('collecting','frozen')),
    reference_frame_count smallint CHECK (reference_frame_count BETWEEN 6 AND 60),
    frozen_at timestamptz,
    CHECK ((reference_state = 'frozen') = (frozen_at IS NOT NULL AND reference_frame_count IS NOT NULL))
);
