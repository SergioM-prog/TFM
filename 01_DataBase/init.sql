-- SQL script to initialize the database schema with its table.

CREATE SCHEMA IF NOT EXISTS raw_football_data;

CREATE TABLE IF NOT EXISTS raw_football_data.raw_matches (
    -- Key match information
    season      VARCHAR(20),
    div         VARCHAR(10),
    match_date  VARCHAR(50),
    match_time  VARCHAR(50),
    hometeam    VARCHAR(100),
    awayteam    VARCHAR(100),
    -- Results (Final and Half-Time)
    fthg        VARCHAR(50),
    ftag        VARCHAR(50),
    ftr         VARCHAR(50),
    hthg        VARCHAR(50),
    htag        VARCHAR(50),
    htr         VARCHAR(50),
    -- Match statistics
    referee     VARCHAR(100),
    h_shot      VARCHAR(50),
    a_shot      VARCHAR(50),    -- 'AS' is a reserved keyword in SQL, so we use 'A_SHOT' instead
    hst         VARCHAR(50),
    ast         VARCHAR(50),
    hf          VARCHAR(50),
    af          VARCHAR(50),
    hc          VARCHAR(50),
    ac          VARCHAR(50),
    hy          VARCHAR(50),
    ay          VARCHAR(50),
    hr          VARCHAR(50),
    ar          VARCHAR(50),
    -- Metadata
    extracted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (season, match_date, hometeam, awayteam)
);

-- Separate table for historical rankings (EPLStandings.csv)
CREATE TABLE IF NOT EXISTS raw_football_data.raw_standings (
    team VARCHAR(100), "2000" INT,
    "2001" INT, "2002" INT, "2003" INT, "2004" INT,
    "2005" INT, "2006" INT, "2007" INT, "2008" INT,
    "2009" INT, "2010" INT, "2011" INT, "2012" INT,
    "2013" INT, "2014" INT, "2015" INT, "2016" INT
);
