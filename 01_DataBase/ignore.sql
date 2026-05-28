

CREATE TABLE IF NOT EXISTS raw_football_data.raw_matches (
    -- Key match information
    match_id            SERIAL PRIMARY KEY,
    div                 VARCHAR(10),
    match_date          DATE,
    match_time          TIME,
    home_team           VARCHAR(100),
    away_team           VARCHAR(100),
    
    -- Results (Final and Half-Time)
    fthg                INT, -- Full Time Home Goals
    ftag                INT, -- Full Time Away Goals
    ftr                 VARCHAR(5),  -- Full Time Result (H, D, A)
    hthg                INT, -- Half Time Home Goals
    htag                INT, -- Half Time Away Goals
    htr                 VARCHAR(5),  -- Half Time Result (H, D, A)
    
    -- Match statistics
    referee             VARCHAR(100),
    home_shots          INT,
    away_shots          INT,
    home_shots_target   INT,
    away_shots_target   INT,
    home_fouls          INT,
    away_fouls          INT,
    home_corners        INT,
    away_corners        INT,
    home_yellow_cards   INT,
    away_yellow_cards   INT,
    home_red_cards      INT,
    away_red_cards      INT,
    
    -- Main Odds Selection (Only Bet365 and Market Averages to not die)
    b365_home           NUMERIC(5,2),
    b365_draw           NUMERIC(5,2),
    b365_away           NUMERIC(5,2),
    avg_home            NUMERIC(5,2), -- Market average for home win
    avg_draw            NUMERIC(5,2),
    avg_away            NUMERIC(5,2),
    
    -- Intake control metadata
    extracted_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);


SELECT * FROM raw_football_data.raw_matches LIMIT 30;