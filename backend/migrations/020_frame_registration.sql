CREATE TABLE registration_samples (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shot_code text NOT NULL REFERENCES shots(code),
    frame_no integer NOT NULL CHECK (frame_no BETWEEN 1 AND 20000),
    revision smallint NOT NULL DEFAULT 1 CHECK (revision BETWEEN 1 AND 10),
    purpose text NOT NULL CHECK (purpose IN ('reference','inspection','redraw')),
    state text NOT NULL CHECK (state IN ('reference','pending','queued','accepted','needs_redraw')),
    job_id bigint REFERENCES jobs(id),
    UNIQUE (shot_code, frame_no, revision),
    UNIQUE (shot_code, id),
    CHECK ((purpose = 'reference') = (state = 'reference')),
    CHECK ((purpose = 'redraw') = (revision > 1))
);
CREATE TABLE fiducials (
    sample_id bigint NOT NULL REFERENCES registration_samples(id),
    corner text NOT NULL CHECK (corner IN ('nw','ne','sw','se')),
    x_error_px double precision NOT NULL CHECK (x_error_px BETWEEN -100 AND 100),
    y_error_px double precision NOT NULL CHECK (y_error_px BETWEEN -100 AND 100),
    PRIMARY KEY (sample_id,corner)
);
