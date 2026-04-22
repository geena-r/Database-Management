import warnings
warnings.filterwarnings('ignore', 'TripleDES has been moved')

import pwinput
import re
from datetime import datetime
from colorama import Fore, Style
from types import SimpleNamespace
import uuid

import atexit

from sshtunnel import SSHTunnelForwarder, BaseSSHTunnelForwarderError
import oracledb

''' Global variables'''
tunnel: SSHTunnelForwarder = None
cursor: oracledb.Cursor = None
connection: oracledb.Connection = None

db_info = SimpleNamespace(
    gateway = "faith.comp.hkbu.edu.hk",
    gw_port = 22,
    ora_host = "orasrv1.comp.hkbu.edu.hk",
    ora_port = 1521,
    srv_name = "pdborcl"
)

def on_exit()->None:
    """Callback function that closes all connections."""
    try:
        cursor.close()
    except:
        pass
    try:
        connection.close()
    except:
        pass
    try:
        tunnel.stop()
    except:
        pass
    print("\n\nAll connections are closed. Good bye!\n\n")

def login_ssh_tunnel()->None:
    """Creates an SSH tunnel."""
    use = input("\nDo you want to use SSH Tunnel? (Y/N) ").strip()
    if len(use) == 0 or (use[0] not in "Yy"):
        return 
    
    username = input("\nEnter your COMP username: ").strip()
    password = pwinput.pwinput(prompt=f"Enter password for {username}/COMP: ", mask="·").strip()

    global tunnel

    try:
        tunnel = SSHTunnelForwarder(
            (db_info.gateway, db_info.gw_port),
            ssh_username=username, 
            ssh_password=password, 
            remote_bind_address=(db_info.ora_host, db_info.ora_port),
            local_bind_address=("localhost", 0))

        tunnel.start()
        db_info.ora_host = "localhost"
        db_info.ora_port = tunnel.local_bind_port
        print(Fore.LIGHTCYAN_EX + f"Tunnel established at localhost:{tunnel.local_bind_port}\n" + Style.RESET_ALL)

    except Exception as ex:
        print(Fore.RED + "Could not enable the SSH tunnel." + Style.RESET_ALL)
        exit()

def login_db()->None:
    """Logs into the Oracle database."""
    username = input("\nEnter your Oracle username: ").strip()
    password = pwinput.pwinput(prompt=f"Enter password for {username}@jumbo: ", mask="·").strip()

    global connection, cursor

    dsn = f"{db_info.ora_host}:{db_info.ora_port}/{db_info.srv_name}"

    try:
        connection = oracledb.connect(user=username, password=password, dsn=dsn)
        cursor = connection.cursor()
        
        # Set date format for demo
        cursor.execute("ALTER SESSION SET NLS_DATE_FORMAT = 'YYYY/MM/DD HH24:MI:SS'")
        
        cursor.execute("SELECT banner FROM v$version")
        print(Fore.LIGHTCYAN_EX + f"\nConnected to {cursor.fetchone()[0]}\n" + Style.RESET_ALL)

    except oracledb.DatabaseError as ex:
        print(Fore.RED + "Invalid username or password. Login denied." + Style.RESET_ALL)
        exit()

def list_all_flights()->None:
    """Show all flights information."""
    cursor.execute("""
        SELECT flight_number, departure_city, destination_city, 
               TO_CHAR(departure_time, 'YYYY/MM/DD HH24:MI:SS'),
               TO_CHAR(arrival_time, 'YYYY/MM/DD HH24:MI:SS'),
               fare, seat_limit, seats_booked
        FROM flight ORDER BY flight_number
    """)
    rows = cursor.fetchall()

    print(Fore.GREEN + "\n" + "=" * 100)
    print(f"{'Flight No':<10} {'Source':<10} {'Dest':<10} {'Departure Time':<22} {'Arrival Time':<22} {'Fare':<8} {'Seat Limit':<10} {'Booked'}")
    print("=" * 100)
    for row in rows:
        print(f"{row[0]:<10} {row[1]:<10} {row[2]:<10} {row[3]:<22} {row[4]:<22} {row[5]:<8.0f} {row[6]:<10} {row[7]}")
    print("=" * 100 + Style.RESET_ALL)

def show_flight_by_no(flight_no: str)->None:
    """Show flight information by flight number."""
    cursor.execute("""
        SELECT flight_number, TO_CHAR(departure_time, 'YYYY/MM/DD HH24:MI:SS'),
               TO_CHAR(arrival_time, 'YYYY/MM/DD HH24:MI:SS'), fare, seat_limit, 
               departure_city, destination_city
        FROM flight WHERE flight_number = :1
    """, [flight_no])
    row = cursor.fetchone()

    if row is None:
        print(Fore.RED + f"Flight {flight_no} not found." + Style.RESET_ALL)
    else:
        print(Fore.YELLOW)
        print(f"Flight_no : {row[0]}")
        print(f"Depart_Time : {row[1]}")
        print(f"Arrive_Time : {row[2]}")
        print(f"Fare : {row[3]:.0f}")
        print(f"Seat Limit: {row[4]}")
        print(f"Source : {row[5]}")
        print(f"Dest : {row[6]}")
        print(Style.RESET_ALL)

def flight_info()->None:
    """Prompts for flight number and shows info."""
    flight_no = input("Enter flight no: ").strip().upper()
    print()
    if len(flight_no) > 0:
        show_flight_by_no(flight_no)

def add_flight()->None:
    """Adds a new flight (demo format: CX108, 2026/03/15/08:00:00, 2026/03/15/20:00:00, 9000, 3, HK, LA)."""
    data = input("Enter flight info (Flight_no, Depart_Time, Arrive_Time, Fare, Seat_Limit, Source, Dest): ").strip()
    parts = [t.strip() for t in data.split(',')]

    if len(parts) < 7:
        print(Fore.RED + "Invalid input." + Style.RESET_ALL)
        return

    flight_no = parts[0].upper()
    # Handle date format with slashes: 2026/03/15/08:00:00
    depart_time_str = parts[1].replace('/', '-')
    arrive_time_str = parts[2].replace('/', '-')
    
    try:
        cursor.execute("""
            INSERT INTO flight 
            (flight_number, departure_city, destination_city, departure_time, arrival_time, fare, seat_limit, seats_booked) 
            VALUES (:1, :2, :3, TO_DATE(:4, 'YYYY-MM-DD HH24:MI:SS'), 
                    TO_DATE(:5, 'YYYY-MM-DD HH24:MI:SS'), :6, :7, 0)
        """, [flight_no, parts[5], parts[6], depart_time_str, arrive_time_str, float(parts[3]), int(parts[4])])
        connection.commit()
        print(Fore.GREEN + f"Succeed to add flight {flight_no}" + Style.RESET_ALL)
    except Exception as ex:
        connection.rollback()
        print(Fore.RED + f"Fail to add flight: {str(ex)}" + Style.RESET_ALL)

def del_flight()->None:
    """Deletes a flight."""
    flight_no = input("Enter flight no to delete: ").strip().upper()

    if len(flight_no) == 0:
        print(Fore.RED + "Invalid input." + Style.RESET_ALL)
        return
    
    try:
        cursor.execute("SELECT flight_number FROM flight WHERE flight_number = :1", [flight_no])
        if cursor.fetchone() is None:
            print(Fore.RED + f"Flight {flight_no} not found." + Style.RESET_ALL)
            return
        
        cursor.execute("DELETE FROM flight WHERE flight_number = :1", [flight_no])
        connection.commit()
        print(Fore.GREEN + f"Succeed to delete the flight {flight_no}" + Style.RESET_ALL)
    except Exception as ex:
        connection.rollback()
        print(Fore.RED + f"Fail to delete flight: {str(ex)}" + Style.RESET_ALL)

def flight_search()->None:
    """
    Search flights with M (max connections) and H (max travel hours).
    Input format: HK, Beijing, 2, 20
    Output format: Total 2 choice(s): (1) CX102, fare: 2000 (2) CX105->CX104, fare: 2250
    """
    data = input("Enter source, destination, max connections, max hours: ").strip()
    parts = [t.strip() for t in data.split(',')]
    
    if len(parts) < 4:
        print(Fore.RED + "Invalid input." + Style.RESET_ALL)
        return
    
    source = parts[0].upper()
    dest = parts[1].upper()
    
    try:
        M = int(parts[2])
        H = int(parts[3])
    except ValueError:
        print(Fore.RED + "M and H must be numbers." + Style.RESET_ALL)
        return
    
    results = []
    
    # Direct flights (1 flight)
    cursor.execute("""
        SELECT flight_number, fare, departure_time, arrival_time
        FROM flight
        WHERE UPPER(departure_city) = :1 AND UPPER(destination_city) = :2
        ORDER BY departure_time
    """, [source, dest])
    
    for row in cursor.fetchall():
        time_diff = row[3] - row[2]
        travel_hours = time_diff.total_seconds() / 3600.0
        if travel_hours <= H:
            results.append(([row[0]], row[1]))
    
    # 2-flight connections
    if M >= 2:
        cursor.execute("""
            SELECT f1.flight_number, f2.flight_number, 
                   f1.fare, f2.fare,
                   f1.departure_time, f1.arrival_time, 
                   f2.departure_time, f2.arrival_time
            FROM flight f1, flight f2
            WHERE UPPER(f1.destination_city) = UPPER(f2.departure_city)
              AND UPPER(f1.departure_city) = :1
              AND UPPER(f2.destination_city) = :2
              AND f2.departure_time > f1.arrival_time
            ORDER BY f1.departure_time
        """, [source, dest])
        
        for row in cursor.fetchall():
            total_time = row[7] - row[4]
            travel_hours = total_time.total_seconds() / 3600.0
            if travel_hours <= H:
                total_fare = (row[2] + row[3]) * 0.9
                results.append(([row[0], row[1]], total_fare))
    
    # 3-flight connections
    if M >= 3:
        cursor.execute("""
            SELECT f1.flight_number, f2.flight_number, f3.flight_number,
                   f1.fare, f2.fare, f3.fare,
                   f1.departure_time, f1.arrival_time, 
                   f2.departure_time, f2.arrival_time,
                   f3.departure_time, f3.arrival_time
            FROM flight f1, flight f2, flight f3
            WHERE UPPER(f1.destination_city) = UPPER(f2.departure_city)
              AND UPPER(f2.destination_city) = UPPER(f3.departure_city)
              AND UPPER(f1.departure_city) = :1
              AND UPPER(f3.destination_city) = :2
              AND f2.departure_time > f1.arrival_time
              AND f3.departure_time > f2.arrival_time
            ORDER BY f1.departure_time
        """, [source, dest])
        
        for row in cursor.fetchall():
            total_time = row[11] - row[6]
            travel_hours = total_time.total_seconds() / 3600.0
            if travel_hours <= H:
                total_fare = (row[3] + row[4] + row[5]) * 0.75
                results.append(([row[0], row[1], row[2]], total_fare))
    
    # Display results in demo format
    if not results:
        print(Fore.GREEN + f"Total 0 choice(s):" + Style.RESET_ALL)
    else:
        output = f"Total {len(results)} choice(s): "
        for i, (flights, fare) in enumerate(results, 1):
            if i > 1:
                output += " "
            if len(flights) == 1:
                output += f"({i}) {flights[0]}, fare: {int(fare)}"
            else:
                output += f"({i}) {'->'.join(flights)}, fare: {int(fare)}"
        print(Fore.GREEN + output + Style.RESET_ALL)
    
    return results

def make_booking()->None:
    """
    Book flights. Input format: C01, CX105, CX104
    Output: Succeed to book a flight for C01, booking id is B1
    """
    data = input("Enter customer id and flight numbers (comma separated): ").strip()
    parts = [t.strip().upper() for t in data.split(',')]
    
    if len(parts) < 2:
        print(Fore.RED + "Invalid input." + Style.RESET_ALL)
        return
    
    customer_id = parts[0]
    flight_numbers = parts[1:]
    
    if len(flight_numbers) > 3:
        print(Fore.RED + "Maximum 3 flights per booking." + Style.RESET_ALL)
        return
    
    # Verify customer exists
    cursor.execute("SELECT name FROM customer WHERE customer_id = :1", [customer_id])
    if cursor.fetchone() is None:
        print(Fore.RED + f"Customer {customer_id} not found." + Style.RESET_ALL)
        return
    
    # Check seat availability before booking
    for fn in flight_numbers:
        cursor.execute("SELECT seat_limit, seats_booked FROM flight WHERE flight_number = :1", [fn])
        row = cursor.fetchone()
        if row is None:
            print(Fore.RED + f"Flight {fn} not found." + Style.RESET_ALL)
            return
        if row[1] >= row[0]:
            print(Fore.RED + f"Fail to book a flight (Flight {fn} is not available)" + Style.RESET_ALL)
            return
    
    # Calculate total fare with discount
    total_fare = 0
    for fn in flight_numbers:
        cursor.execute("SELECT fare FROM flight WHERE flight_number = :1", [fn])
        row = cursor.fetchone()
        total_fare += row[0]
    
    if len(flight_numbers) == 2:
        total_fare = total_fare * 0.9
    elif len(flight_numbers) == 3:
        total_fare = total_fare * 0.75
    
    # Generate booking ID (B1, B2, etc.)
    cursor.execute("SELECT MAX(TO_NUMBER(SUBSTR(booking_id, 2))) FROM booking WHERE booking_id LIKE 'B%'")
    row = cursor.fetchone()
    next_id = (row[0] or 0) + 1
    booking_id = f"B{next_id}"
    
    try:
        # Begin transaction
        cursor.execute("INSERT INTO booking (booking_id, customer_id, total_fare) VALUES (:1, :2, :3)",
                      [booking_id, customer_id, total_fare])
        
        for i, fn in enumerate(flight_numbers, 1):
            cursor.execute("""
                INSERT INTO booking_flight (booking_id, connection_num, flight_number)
                VALUES (:1, :2, :3)
            """, [booking_id, i, fn])
        
        connection.commit()
        print(Fore.GREEN + f"Succeed to book a flight for {customer_id}, booking id is {booking_id}" + Style.RESET_ALL)
        
    except oracledb.DatabaseError as ex:
        connection.rollback()
        error_msg = str(ex)
        if "20001" in error_msg:
            print(Fore.RED + f"Fail to book a flight (Flight is full)" + Style.RESET_ALL)
        else:
            print(Fore.RED + f"Fail to book a flight: {error_msg}" + Style.RESET_ALL)

def cancel_booking()->None:
    """Cancel a booking. Input format: C01, B1"""
    data = input("Enter customer id and booking id (e.g., C01, B1): ").strip()
    parts = [t.strip().upper() for t in data.split(',')]
    
    if len(parts) < 2:
        print(Fore.RED + "Invalid input. Please use format: C01, B1" + Style.RESET_ALL)
        return
    
    customer_id = parts[0]
    booking_id = parts[1]
    
    # Verify booking exists and belongs to customer
    cursor.execute("""
        SELECT booking_id FROM booking 
        WHERE booking_id = :1 AND customer_id = :2
    """, [booking_id, customer_id])
    
    if cursor.fetchone() is None:
        print(Fore.RED + f"Booking {booking_id} for customer {customer_id} not found." + Style.RESET_ALL)
        return
    
    try:
        # Delete booking (cascade will delete from BOOKING_FLIGHT and trigger will update seats)
        cursor.execute("DELETE FROM booking WHERE booking_id = :1", [booking_id])
        connection.commit()
        print(Fore.GREEN + f"Booking {booking_id} for customer {customer_id} is cancelled" + Style.RESET_ALL)
    except Exception as ex:
        connection.rollback()
        print(Fore.RED + f"Fail to cancel booking: {str(ex)}" + Style.RESET_ALL)

def print_menu():
    print(Fore.CYAN)
    print("=" * 50)
    print("        FLIGHT RESERVATION SYSTEM")
    print("=" * 50)
    print("(1) Show all flights")
    print("(2) Show flight info by flight no")
    print("(3) Add flight")
    print("(4) Delete flight")
    print("(5) Search flights (Source, Dest, M, H)")
    print("(6) Make a booking")
    print("(7) Cancel a booking")
    print("(8) Show flights table (seats status)")
    print("(9) Quit")
    print("=" * 50)
    print(Style.RESET_ALL)

atexit.register(on_exit)

login_ssh_tunnel()
login_db()

print(Fore.GREEN + "\nWelcome to Flight Reservation System\n" + Style.RESET_ALL)

while True:
    print_menu()
    option = input("Please choose an option (1-9): ").strip()

    if option == "1":
        list_all_flights()
    elif option == "2":
        flight_info()
    elif option == "3":
        add_flight()
    elif option == "4":
        del_flight()
    elif option == "5":
        flight_search()
    elif option == "6":
        make_booking()
    elif option == "7":
        cancel_booking()
    elif option == "8":
        show_flight_table()
    elif option == "9":
        break
    else:
        print(Fore.RED + "Invalid option number." + Style.RESET_ALL)