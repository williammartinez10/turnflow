import psycopg2

#DB_CONFIG = {
#    "dbname": "TurnFlow_Database",
#    "user": "dbuser",
#    "password": "Medical@ffice20",
#    "host": "localhost",
#    "port": 8982,
#}  # client config

# ===== Database Configuration =====

# PostgreSQL connection settings for the TurnFlow database.
DB_CONFIG = {
    "dbname": "turnflow_database",
    "user": "turnflow_database_user",
    "password": "A07ZR9U3djPACmmKT34d4YLrfsJYETSf",
    "host": "dpg-dc30o08u01pc73d96ks0-a.virginia-postgres.render.com",
    "port": 5432,
}  # server config

# Establish the database connection and create a cursor.
conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()
# Defines the database schema and its associated constraints.
query = """
# -- ===== Database Reset =====
# 
# -- Remove existing tables before recreating the database schema.
# -- WARNING: This operation permanently deletes existing table data.
DROP TABLE IF EXISTS customer CASCADE;
DROP TABLE IF EXISTS next_customer CASCADE;
DROP TABLE IF EXISTS staff_queue_assignment CASCADE;
DROP TABLE IF EXISTS queue_history CASCADE;
DROP TABLE IF EXISTS queue CASCADE;
DROP TABLE IF EXISTS staff_privilege CASCADE;
DROP TABLE IF EXISTS staff CASCADE;
DROP TABLE IF EXISTS service CASCADE;
DROP TABLE IF EXISTS admin CASCADE;


-- ===== Administrator Management =====

-- Stores Administrator accounts, organization information,
-- and invitation codes used during Staff registration.
CREATE TABLE admin(
admin_id serial PRIMARY KEY,
full_name TEXT,
email TEXT,
password TEXT,
organization_name TEXT,
invitation_code TEXT UNIQUE
);


-- ===== Service and Queue Management =====

-- Stores Services created and managed by an Administrator.
-- Service names must be unique within each organization.
CREATE TABLE service(
service_id SERIAL PRIMARY KEY,
service_name TEXT NOT NULL,
description TEXT,
active BOOLEAN NOT NULL DEFAULT TRUE,
estimated_duration INTEGER NOT NULL DEFAULT 0,
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
UNIQUE (admin_id, service_name)
);

-- Stores Queues associated with Services and Administrators.
-- Each Queue has a unique code used for Customer registration.
CREATE TABLE queue (
queue_id SERIAL PRIMARY KEY,
queue_code TEXT UNIQUE,
queue_name TEXT,
prefix TEXT,
description TEXT,
service_id INTEGER NOT NULL REFERENCES service(service_id),
active BOOLEAN NOT NULL DEFAULT TRUE,

-- Indicates whether the Queue is waiting for active tickets
-- to be resolved before becoming disabled.
pending_disable BOOLEAN NOT NULL DEFAULT FALSE,
    
    
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
organization_name TEXT,
time_list INTERVAL[],

-- Preserves sequential ticket numbering independently
-- of existing Customer records.
last_ticket_number INTEGER NOT NULL DEFAULT 0,
service_duration_history DOUBLE PRECISION[] NOT NULL DEFAULT ARRAY[]::DOUBLE PRECISION[]
);


-- ===== Historical Queue Statistics =====

-- Stores historical waiting and service durations
-- without retaining Customer personal information.
-- Supports waiting-time estimation and Admin statistics.
CREATE TABLE queue_history (
    history_id SERIAL PRIMARY KEY,
    queue_id INTEGER NOT NULL REFERENCES queue(queue_id) ON DELETE CASCADE,
    waiting_time INTERVAL NOT NULL,
    service_time INTERVAL
);


-- ===== Customer and Ticket Management =====

-- Stores Customer tickets, Queue assignments,
-- Staff assignments, and ticket status information.
CREATE TABLE customer(
customer_id serial PRIMARY KEY,
ticket_id integer,
phone_number TEXT,
queue_id integer,
FOREIGN KEY (queue_id) REFERENCES queue(queue_id) ON DELETE CASCADE,

time TIMESTAMPTZ,
staff_id INTEGER,
-- Stores accumulated waiting and service durations.
waiting_time INTERVAL NOT NULL DEFAULT INTERVAL '0 seconds',
service_time INTERVAL,

-- Records timestamps associated with the Customer's progress.
waiting_started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
called_time TIMESTAMPTZ,
service_started_at TIMESTAMPTZ,
    
-- Stores the hashed token used by skipped Customers to return to the Queue.
return_token_hash TEXT,
approaching_sms_claimed_at TIMESTAMPTZ,
completed_time TIMESTAMPTZ,
    
-- Represents the Customer's current stage in the Queue. 
status TEXT NOT NULL DEFAULT 'waiting'
);

-- Stores references used to track the next Customer in a Queue.
CREATE TABLE next_customer(
next_customer_id integer PRIMARY KEY,
FOREIGN KEY (next_customer_id) REFERENCES customer(customer_id) ON DELETE CASCADE,
queue_id integer,
FOREIGN KEY (queue_id) REFERENCES queue(queue_id),
time TIMESTAMPTZ
);

-- Prevents a Customer from holding multiple active tickets with the same phone number in a single Queue.
CREATE UNIQUE INDEX customer_unique_active_phone_per_queue
ON customer (queue_id, phone_number)
WHERE status IN ('waiting', 'called', 'attending', 'skipped');


-- ===== Staff Management and Queue Access =====

-- Stores Staff privilege definitions and associated Staff members.
CREATE TABLE staff_privilege(
staff_priv_id serial PRIMARY KEY,
staff_privilege TEXT,
staff_with_priv TEXT[]
);

-- Stores Staff accounts associated with an Administrator.
-- The active status represents the Staff member's availability.
CREATE TABLE staff(
staff_id serial PRIMARY KEY,
full_name TEXT,
email TEXT,
password TEXT,
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
active BOOLEAN NOT NULL DEFAULT FALSE
);

-- Establishes a many-to-many relationship between Staff and Queues.
-- The composite primary key prevents duplicate Queue assignments.
CREATE TABLE staff_queue_assignment(
staff_id INTEGER NOT NULL
REFERENCES staff(staff_id)
ON DELETE CASCADE,

queue_id INTEGER NOT NULL
REFERENCES queue(queue_id)
ON DELETE CASCADE,

PRIMARY KEY (staff_id, queue_id)
);


-- ===== Staff and Customer Constraints =====

-- Associates a Customer with the Staff handling the ticket.
-- Removes the association if the corresponding Staff is deleted.
ALTER TABLE customer
ADD CONSTRAINT customer_staff_id_fkey
FOREIGN KEY (staff_id) REFERENCES staff(staff_id)
ON DELETE SET NULL;

-- Prevents a Staff member from handling multiple Customers simultaneously, including Customers in different Queues.
CREATE UNIQUE INDEX customer_unique_busy_per_staff
ON customer (staff_id)
WHERE status IN ('called', 'attending')
  AND staff_id IS NOT NULL;
"""

# ===== Database Initialization =====

# Execute the schema definition and commit the database changes.
cur.execute(query)
conn.commit()
cur.close()
conn.close()
print("Tables Created")



# unused
# DROP TABLE IF EXISTS user_log CASCADE;
# CREATE TABLE user_log(
# log_id serial PRIMARY KEY,
# phone_number TEXT,
# queue_code TEXT,
# time TIMESTAMPTZ
# );