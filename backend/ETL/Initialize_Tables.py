import psycopg2

#DB_CONFIG = {
#    "dbname": "TurnFlow_Database",
#    "user": "dbuser",
#    "password": "Medical@ffice20",
#    "host": "localhost",
#    "port": 8982,
#}  # client config

DB_CONFIG = {
    "dbname": "turnflow_database",
    "user": "turnflow_database_user",
    "password": "A07ZR9U3djPACmmKT34d4YLrfsJYETSf",
    "host": "dpg-dc30o08u01pc73d96ks0-a.virginia-postgres.render.com",
    "port": 5432,
}  # server config

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()
query = """
DROP TABLE IF EXISTS customer CASCADE;
DROP TABLE IF EXISTS next_customer CASCADE;
DROP TABLE IF EXISTS staff_queue_assignment CASCADE;
DROP TABLE IF EXISTS queue_history CASCADE;
DROP TABLE IF EXISTS queue CASCADE;
DROP TABLE IF EXISTS staff_privilege CASCADE;
DROP TABLE IF EXISTS staff CASCADE;
DROP TABLE IF EXISTS service CASCADE;
DROP TABLE IF EXISTS admin CASCADE;

CREATE TABLE admin(
admin_id serial PRIMARY KEY,
full_name TEXT,
email TEXT,
password TEXT,
organization_name TEXT,
invitation_code TEXT UNIQUE
);

CREATE TABLE service(
service_id SERIAL PRIMARY KEY,
service_name TEXT NOT NULL,
description TEXT,
active BOOLEAN NOT NULL DEFAULT TRUE,
estimated_duration INTEGER NOT NULL DEFAULT 0,
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
UNIQUE (admin_id, service_name)
);

CREATE TABLE queue (
queue_id SERIAL PRIMARY KEY,
queue_code TEXT UNIQUE,
queue_name TEXT,
prefix TEXT,
description TEXT,
service_id INTEGER NOT NULL REFERENCES service(service_id),
active BOOLEAN NOT NULL DEFAULT TRUE,
pending_disable BOOLEAN NOT NULL DEFAULT FALSE,
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
organization_name TEXT,
time_list INTERVAL[],
last_ticket_number INTEGER NOT NULL DEFAULT 0,
service_duration_history DOUBLE PRECISION[] NOT NULL DEFAULT ARRAY[]::DOUBLE PRECISION[]
);

CREATE TABLE queue_history (
    history_id SERIAL PRIMARY KEY,
    queue_id INTEGER NOT NULL REFERENCES queue(queue_id) ON DELETE CASCADE,
    waiting_time INTERVAL NOT NULL,
    service_time INTERVAL
);

CREATE TABLE customer(
customer_id serial PRIMARY KEY,
ticket_id integer,
phone_number TEXT,
queue_id integer,
FOREIGN KEY (queue_id) REFERENCES queue(queue_id) ON DELETE CASCADE,

time TIMESTAMPTZ,
staff_id INTEGER,
waiting_time INTERVAL NOT NULL DEFAULT INTERVAL '0 seconds',
service_time INTERVAL,
waiting_started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
called_time TIMESTAMPTZ,
service_started_at TIMESTAMPTZ,
return_token_hash TEXT,
approaching_sms_claimed_at TIMESTAMPTZ,
completed_time TIMESTAMPTZ,

status TEXT NOT NULL DEFAULT 'waiting'
);

CREATE TABLE next_customer(
next_customer_id integer PRIMARY KEY,
FOREIGN KEY (next_customer_id) REFERENCES customer(customer_id) ON DELETE CASCADE,
queue_id integer,
FOREIGN KEY (queue_id) REFERENCES queue(queue_id),
time TIMESTAMPTZ
);

-- Allow only one active ticket per phone number in each queue.
CREATE UNIQUE INDEX customer_unique_active_phone_per_queue
ON customer (queue_id, phone_number)
WHERE status IN ('waiting', 'called', 'attending', 'skipped');

CREATE TABLE staff_privilege(
staff_priv_id serial PRIMARY KEY,
staff_privilege TEXT,
staff_with_priv TEXT[]
);

CREATE TABLE staff(
staff_id serial PRIMARY KEY,
full_name TEXT,
email TEXT,
password TEXT,
admin_id INTEGER NOT NULL REFERENCES admin(admin_id),
active BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE staff_queue_assignment(
staff_id INTEGER NOT NULL
REFERENCES staff(staff_id)
ON DELETE CASCADE,

queue_id INTEGER NOT NULL
REFERENCES queue(queue_id)
ON DELETE CASCADE,

PRIMARY KEY (staff_id, queue_id)
);

ALTER TABLE customer
ADD CONSTRAINT customer_staff_id_fkey
FOREIGN KEY (staff_id) REFERENCES staff(staff_id)
ON DELETE SET NULL;

CREATE UNIQUE INDEX customer_unique_busy_per_staff
ON customer (staff_id)
WHERE status IN ('called', 'attending')
  AND staff_id IS NOT NULL;
"""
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