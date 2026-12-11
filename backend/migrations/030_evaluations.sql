CREATE TABLE alignment_checks (
    sample_id bigint PRIMARY KEY REFERENCES registration_samples(id),
    residual_px double precision NOT NULL CHECK (residual_px >= 0),
    residual_limit_px double precision NOT NULL CHECK (residual_limit_px > 0),
    adjustment_px double precision NOT NULL CHECK (adjustment_px >= 0),
    principal_variance double precision NOT NULL CHECK (principal_variance BETWEEN 0 AND 1),
    cause text NOT NULL CHECK (cause IN ('in_tolerance','local_warp','travel_too_large')),
    worst_corner text NOT NULL CHECK (worst_corner IN ('nw','ne','sw','se')),
    evaluated_at timestamptz NOT NULL DEFAULT now()
);
