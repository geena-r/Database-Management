-- Drop triggers
DROP TRIGGER trg_update_seats_booked;
DROP TRIGGER trg_update_seats_cancel;
DROP TRIGGER check_seat_limit;
DROP TRIGGER check_connection;

-- Drop tables with cascade constraints
DROP TABLE BOOKING_FLIGHT CASCADE CONSTRAINTS;
DROP TABLE BOOKING CASCADE CONSTRAINTS;
DROP TABLE FLIGHT CASCADE CONSTRAINTS;
DROP TABLE CUSTOMER CASCADE CONSTRAINTS;

-- Confirm cleanup
SELECT table_name FROM user_tables;
SELECT trigger_name FROM user_triggers;

COMMIT;