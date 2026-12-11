CREATE TABLE redraw_tickets (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    shot_code text NOT NULL REFERENCES shots(code),
    frame_no integer NOT NULL,
    opened_sample_id bigint NOT NULL UNIQUE,
    latest_sample_id bigint NOT NULL UNIQUE,
    state text NOT NULL DEFAULT 'open' CHECK (state IN ('open','awaiting_recheck','released')),
    released_at timestamptz,
    FOREIGN KEY (shot_code,opened_sample_id) REFERENCES registration_samples(shot_code,id),
    FOREIGN KEY (shot_code,latest_sample_id) REFERENCES registration_samples(shot_code,id),
    UNIQUE (shot_code,frame_no),
    CHECK ((state = 'released') = (released_at IS NOT NULL))
);
