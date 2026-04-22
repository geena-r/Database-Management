-- Clean up existing tables (run drop script first if needed)
DROP TRIGGER trg_update_seats_booked;
DROP TRIGGER trg_update_seats_cancel;
DROP TRIGGER check_seat_limit;
DROP TRIGGER check_connection;

DROP TABLE BOOKING_FLIGHT CASCADE CONSTRAINTS;
DROP TABLE BOOKING CASCADE CONSTRAINTS;
DROP TABLE FLIGHT CASCADE CONSTRAINTS;
DROP TABLE CUSTOMER CASCADE CONSTRAINTS;


CREATE TABLE FLIGHT (
    flight_number VARCHAR(10),
    departure_time DATE NOT NULL,
    arrival_time DATE NOT NULL,
    fare REAL NOT NULL,
    seat_limit INTEGER NOT NULL,
    departure_city VARCHAR(50) NOT NULL,
    destination_city VARCHAR(50) NOT NULL,
    seats_booked INTEGER DEFAULT 0 NOT NULL,
    PRIMARY KEY (flight_number),
    CHECK(seat_limit > 0),
    CHECK (departure_city <> destination_city),
    CHECK (arrival_time > departure_time)
);

CREATE TABLE CUSTOMER (
    customer_id VARCHAR(20) NOT NULL,
    name VARCHAR(50) NOT NULL,
    nationality VARCHAR(50) NOT NULL,
    passport_number VARCHAR(20) NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE (passport_number)
);

CREATE TABLE BOOKING (
    booking_id VARCHAR(20) NOT NULL,
    customer_id VARCHAR(20) NOT NULL,
    total_fare REAL NOT NULL,
    Booking_date DATE DEFAULT SYSDATE NOT NULL,
    PRIMARY KEY (booking_id),
    FOREIGN KEY (customer_id) REFERENCES CUSTOMER(customer_id)
);

CREATE TABLE BOOKING_FLIGHT (
    booking_id VARCHAR(20),
    connection_num INTEGER NOT NULL,
    flight_number VARCHAR(10) NOT NULL,
    PRIMARY KEY (booking_id, connection_num),
    FOREIGN KEY (booking_id) REFERENCES BOOKING(booking_id) ON DELETE CASCADE,
    FOREIGN KEY (flight_number) REFERENCES FLIGHT(flight_number),
    CHECK (connection_num BETWEEN 1 AND 3),
    UNIQUE (booking_id, flight_number)
);


-- Trigger 1: Check seat limit before inserting (FIXED - no mutating table error)
CREATE OR REPLACE TRIGGER check_seat_limit
BEFORE INSERT ON BOOKING_FLIGHT
FOR EACH ROW
DECLARE
    current_booked INTEGER;
    max_seats INTEGER;
BEGIN
    -- Get current seats_booked from FLIGHT table
    SELECT seats_booked, seat_limit INTO current_booked, max_seats
    FROM FLIGHT
    WHERE flight_number = :new.flight_number;
    
    IF current_booked >= max_seats THEN
        RAISE_APPLICATION_ERROR(-20001, 'Flight ' || :new.flight_number || ' is full');
    END IF;
END;
/

-- Trigger 2: Check connection validity
CREATE OR REPLACE TRIGGER check_connection
BEFORE INSERT ON BOOKING_FLIGHT
FOR EACH ROW
DECLARE
    pre_dest VARCHAR(50);
    pre_arriv DATE;
    new_dep VARCHAR(50);
    new_dep_time DATE;
BEGIN
    IF :new.connection_num > 1 THEN
        SELECT f.destination_city, f.arrival_time
        INTO pre_dest, pre_arriv
        FROM BOOKING_FLIGHT bf, FLIGHT f
        WHERE bf.flight_number = f.flight_number
            AND bf.booking_id = :new.booking_id
            AND bf.connection_num = :new.connection_num - 1;

        SELECT departure_city, departure_time
        INTO new_dep, new_dep_time
        FROM FLIGHT
        WHERE flight_number = :new.flight_number;

        IF pre_dest <> new_dep THEN
            RAISE_APPLICATION_ERROR(-20002, 'Flights not connected properly');
        END IF;

        IF new_dep_time <= pre_arriv THEN
            RAISE_APPLICATION_ERROR(-20003, 'Connecting flight must depart after previous arrival');
        END IF;
    END IF;
END;
/

-- Trigger 3: Update seats_booked on insert
CREATE OR REPLACE TRIGGER trg_update_seats_booked
AFTER INSERT ON BOOKING_FLIGHT
FOR EACH ROW
BEGIN
    UPDATE FLIGHT 
    SET seats_booked = seats_booked + 1
    WHERE flight_number = :NEW.flight_number;
END;
/

-- Trigger 4: Update seats_booked on delete (cancel booking)
CREATE OR REPLACE TRIGGER trg_update_seats_cancel
AFTER DELETE ON BOOKING_FLIGHT
FOR EACH ROW
BEGIN
    UPDATE FLIGHT 
    SET seats_booked = seats_booked - 1
    WHERE flight_number = :OLD.flight_number;
END;
/


-- Set date format
ALTER SESSION SET NLS_DATE_FORMAT = 'YYYY/MM/DD HH24:MI:SS';

-- Insert Customers
INSERT INTO CUSTOMER VALUES ('C01', 'Alice', 'CHN', 'P1234567');
INSERT INTO CUSTOMER VALUES ('C02', 'Bob', 'UK', 'P1111111');
INSERT INTO CUSTOMER VALUES ('C03', 'Cole', 'US', 'P7654321');

-- Insert Flights
-- Format: (flight_number, departure_time, arrival_time, fare, seat_limit, departure_city, destination_city, seats_booked)
INSERT INTO FLIGHT VALUES ('CX100', TO_DATE('2026/03/15 12:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 16:00:00', 'YYYY/MM/DD HH24:MI:SS'), 2000, 3, 'HK', 'Tokyo', 0);
INSERT INTO FLIGHT VALUES ('CX101', TO_DATE('2026/03/15 18:30:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 23:30:00', 'YYYY/MM/DD HH24:MI:SS'), 4000, 3, 'Tokyo', 'New York', 0);
INSERT INTO FLIGHT VALUES ('CX102', TO_DATE('2026/03/15 10:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 13:00:00', 'YYYY/MM/DD HH24:MI:SS'), 2000, 1, 'HK', 'Beijing', 0);
INSERT INTO FLIGHT VALUES ('CX103', TO_DATE('2026/03/15 15:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 18:00:00', 'YYYY/MM/DD HH24:MI:SS'), 1500, 3, 'Beijing', 'Tokyo', 0);
INSERT INTO FLIGHT VALUES ('CX104', TO_DATE('2026/03/15 10:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 14:00:00', 'YYYY/MM/DD HH24:MI:SS'), 1500, 3, 'New York', 'Beijing', 0);
INSERT INTO FLIGHT VALUES ('CX105', TO_DATE('2026/03/15 04:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 09:00:00', 'YYYY/MM/DD HH24:MI:SS'), 1000, 2, 'HK', 'New York', 0);
INSERT INTO FLIGHT VALUES ('CX106', TO_DATE('2026/03/15 23:40:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/16 03:00:00', 'YYYY/MM/DD HH24:MI:SS'), 5000, 3, 'New York', 'LA', 0);
INSERT INTO FLIGHT VALUES ('CX107', TO_DATE('2026/03/15 08:00:00', 'YYYY/MM/DD HH24:MI:SS'), TO_DATE('2026/03/15 11:00:00', 'YYYY/MM/DD HH24:MI:SS'), 1500, 3, 'Beijing', 'Tokyo', 0);

COMMIT;



-- Display Customers
COLUMN customer_id FORMAT A15
COLUMN name FORMAT A20
COLUMN nationality FORMAT A15
COLUMN passport_number FORMAT A20

SELECT * FROM CUSTOMER;

-- Display Flights with formatted output
COLUMN flight_number FORMAT A10
COLUMN departure_city FORMAT A15
COLUMN destination_city FORMAT A15
COLUMN departure_time FORMAT A22
COLUMN arrival_time FORMAT A22

SELECT flight_number, 
       departure_city, 
       destination_city,
       TO_CHAR(departure_time, 'YYYY/MM/DD HH24:MI:SS') AS departure_time,
       TO_CHAR(arrival_time, 'YYYY/MM/DD HH24:MI:SS') AS arrival_time,
       fare, 
       seat_limit, 
       seats_booked
FROM FLIGHT 
ORDER BY flight_number;

-- Display Triggers
SELECT trigger_name, status FROM user_triggers ORDER BY trigger_name;

COMMIT;
