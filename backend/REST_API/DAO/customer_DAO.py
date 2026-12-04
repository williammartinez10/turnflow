from backend.REST_API.dbpool import database_cursor
from backend.REST_API.DAO.queue_DAO import queueDAO, Queue
import psycopg2
from pydantic import BaseModel
from typing import Optional
from psycopg2.extras import DictCursor
import datetime
from fastapi import HTTPException

class Customer(BaseModel):
  customer_id: Optional[int] = None
  ticket_id: Optional[int] = None
  phone_number: Optional[str] = None
  queue_code: Optional[str] = None
  time: Optional[datetime.datetime] = None
  called_time: Optional[datetime.datetime] = None
  completed_time: Optional[datetime.datetime] = None
  status: Optional[str] = None

class customerDAO:
  def has_active_ticket3(self, queue_code: str, phone_number: str):
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
        SELECT customer.customer_id
        FROM customer
        JOIN queue ON customer.queue_id = queue.queue_id
        WHERE queue.queue_code = %s
        AND customer.phone_number = %s
        AND customer.status IN ('waiting', 'called', 'skipped')
        LIMIT 1
        """
        # Check for an active ticket with this phone number in the same queue.
        cur.execute(query, (queue_code, phone_number))
        cashe = cur.fetchone()
        conn.commit()
      return cashe is not None

  def add_customer3(self, new_customer: Customer):
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        # Reserve a queue-local number even when all earlier tickets were deleted.
        cur.execute(
            """
            UPDATE queue
            SET last_ticket_number = last_ticket_number + 1
            FROM service
            WHERE queue.queue_code = %s
              AND queue.service_id = service.service_id
              AND queue.active
              AND NOT queue.pending_disable
              AND service.active
            RETURNING queue.queue_id, queue.last_ticket_number
            """,
            (new_customer.queue_code,),
        )
        queue = cur.fetchone()
        if queue is None:
            raise HTTPException(status_code=404, detail="queue missing")

        cur.execute(
            """
            INSERT INTO customer (ticket_id, phone_number, queue_id, time)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (queue_id, phone_number)
            WHERE status IN ('waiting', 'called', 'skipped')
            DO NOTHING
            RETURNING customer_id, time, status
            """,
            (queue["last_ticket_number"], new_customer.phone_number, queue["queue_id"]),
        )
        customer = cur.fetchone()
        if customer is None:
            raise HTTPException(
                status_code=409,
                detail="You already have an active ticket in this queue. Use Find My Ticket to view it.",
            )
        conn.commit()

      new_customer.ticket_id = queue["last_ticket_number"]
      new_customer.customer_id = customer["customer_id"]
      new_customer.time = customer["time"]
      new_customer.status = customer["status"]
      next_customer = self.get_next_customer3(new_customer.queue_code)
      if next_customer is not None and next_customer.customer_id == new_customer.customer_id:
          self.set_next_customer3(new_customer.customer_id, new_customer.queue_code)
      return new_customer

  def get_ticket3(self, queue_code: str, ticket_number: int):
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
        SELECT
            customer.ticket_id AS ticket_number,
            queue.queue_code,
            queue.queue_name,
            service.service_name AS service,
            customer.status,
            admin.organization_name,
            queue.service_duration_history AS service_samples,
            (
                SELECT EXTRACT(EPOCH FROM (NOW() - serving.called_time))
                FROM customer AS serving
                WHERE serving.queue_id = customer.queue_id
                  AND serving.status = 'called'
                  AND customer.status = 'waiting'
                ORDER BY serving.ticket_id
                LIMIT 1
            ) AS serving_elapsed_seconds,
            CASE
                WHEN customer.status = 'waiting'
                THEN (
                    SELECT COUNT(*)
                    FROM customer AS ahead
                    WHERE ahead.queue_id = customer.queue_id
                    AND ahead.status = 'waiting'
                    AND ahead.ticket_id < customer.ticket_id
                )
                ELSE NULL
            END AS people_ahead,
            ARRAY(
                SELECT serving.ticket_id
                FROM customer AS serving
                WHERE serving.queue_id = customer.queue_id
                AND serving.status = 'called'
                ORDER BY serving.ticket_id
            ) AS now_serving
        FROM customer
        JOIN queue ON customer.queue_id = queue.queue_id
        JOIN service ON queue.service_id = service.service_id
        LEFT JOIN admin ON queue.admin_id = admin.admin_id
        WHERE queue.queue_code = %s
        AND customer.ticket_id = %s
        """
        # Retrieve the ticket and Queue statistics without Customer contact information.
        cur.execute(query, (queue_code, ticket_number))
        cashe = cur.fetchone()
        conn.commit()

      if cashe == None:
          raise HTTPException(status_code=404, detail="ticket missing")

      ticket = dict(cashe)
      service_samples = sorted(
          (float(sample) for sample in ticket.pop("service_samples")),
          reverse=True,
      )
      serving_elapsed = ticket.pop("serving_elapsed_seconds")
      ticket["position"] = None
      ticket["estimated_wait_seconds"] = None

      if ticket["status"] != "waiting":
          return ticket

      people_ahead = ticket["people_ahead"]
      ticket["position"] = people_ahead + 1
      serving_count = len(ticket["now_serving"])

      if serving_count == 0 and people_ahead == 0:
          ticket["estimated_wait_seconds"] = 0
          return ticket

      # This estimate assumes the queue serves one ticket at a time.
      if not service_samples or serving_count > 1:
          return ticket

      average_service = sum(service_samples) / len(service_samples)
      remaining_service = 0.0

      if serving_count == 1:
          if serving_elapsed is None:
              return ticket

          elapsed = max(0.0, float(serving_elapsed))
          longer_samples = [
              duration for duration in service_samples if duration > elapsed
          ]

          # Keep a rough estimate while Staff is still serving this ticket.
          remaining_service = max(60.0, average_service * 0.25)
          if longer_samples:
              historical_remaining = sum(longer_samples) / len(longer_samples) - elapsed
              remaining_service = max(remaining_service, historical_remaining)

      total_wait = remaining_service + people_ahead * average_service
      ticket["estimated_wait_seconds"] = max(1, round(total_wait))
      return ticket

  def list_customers3(self, queue_code: str):
      queue_id = queueDAO().get_withcode_queue3(queue_code).queue_id
      customer_list: list[Customer] = []
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
        SELECT * FROM customer
        WHERE queue_id = %s
        ORDER BY ticket_id DESC
        """
        #set up query to make call to database
        cur.execute(query, (queue_id,))
        count = 0
        for row in cur:
          customer_list.append(Customer(**row))
          customer_list[count].queue_code = queue_code
          count+=1
        conn.commit()
      return customer_list
      #return customers from the specified queue, or an empty list

  # ===== Dashboard Statistics =====

  # Counts all customers with an active ticket in queues owned by the admin.
  def count_waiting_customers3(self, admin_id: int):
      with database_cursor() as (conn, cur):

        query = """
                SELECT COUNT(*)
                FROM customer
                         JOIN queue ON customer.queue_id = queue.queue_id
                WHERE queue.admin_id = %s
                  AND customer.status IN ('waiting', 'called', 'skipped') \
                """

        cur.execute(query, (admin_id,))
        count = cur.fetchone()[0]

      return count

  # ===== End Dashboard Statistics =====


  def call_customer3(self, queue_code: str):
      queue_id = queueDAO().get_withcode_queue3(queue_code).queue_id
      cashe: Customer
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
                UPDATE customer
                SET
                    status = 'called',
                    called_time = NOW()
                WHERE customer_id = (
                    SELECT customer_id
                    FROM customer
                    WHERE queue_id = %s
                      AND status = 'waiting'
                    ORDER BY ticket_id
                    LIMIT 1
                )
                AND status = 'waiting'
                RETURNING *
                """
  #      DELETE FROM next_customer
  #      WHERE next_customer_id = (
  #        SELECT next_customer_id FROM next_customer
  #        WHERE queue_id = %s
  #      )
  #      """
  #      #set up query to make call to database
  #      cur.execute(query, (queue_id,))
  #      query = """
  #      DELETE FROM customer
  #      WHERE customer_id = (
  #        SELECT customer_id FROM customer
  #        WHERE queue_id = %s
  #        ORDER BY ticket_id
  #        LIMIT 1
  #      )
  #      RETURNING *
  #      """ old pop_customer code, under verification

        #set up query to make call to database
        cur.execute(query, (queue_id,))
        cashe = cur.fetchone()
        conn.commit()

      if cashe == None:
         raise HTTPException(status_code=404, detail="queue missing or empty")
      
      retired_customer = Customer(
          customer_id=cashe["customer_id"],
          ticket_id=cashe["ticket_id"],
          phone_number=cashe["phone_number"],
          queue_code=queue_code,
          time=cashe["time"],
          called_time=cashe["called_time"],
          status=cashe["status"]
      )

      next_customer = customerDAO().get_next_customer3(queue_code)
      
      if next_customer != None:
        queueDAO().update_wait_time(datetime.datetime.now(datetime.timezone.utc) - next_customer.time, next_customer.queue_code)
        customerDAO().set_next_customer3(next_customer.customer_id, next_customer.queue_code)
      return retired_customer
      #return the customer removed from the specified queue

  def pop_customer3(self, queue_code: str, ticket_id: int):
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        # Serialize ticket creation and completion for this queue.
        cur.execute(
            "SELECT queue_id FROM queue WHERE queue_code = %s FOR UPDATE",
            (queue_code,),
        )
        queue = cur.fetchone()
        if queue is None:
            raise HTTPException(status_code=404, detail="queue missing")

        queue_id = queue["queue_id"]
        cur.execute(
            """
            DELETE FROM customer
            WHERE queue_id = %s AND ticket_id = %s AND status = 'called'
            RETURNING customer_id, ticket_id, time, called_time,
                      clock_timestamp() AS completed_time
            """,
            (queue_id, ticket_id),
        )
        customer = cur.fetchone()
        if customer is None:
            raise HTTPException(status_code=404, detail="Called customer not found.")

        if customer["called_time"] is not None:
            duration = (customer["completed_time"] - customer["called_time"]).total_seconds()
            if duration > 0:
                cur.execute(
                    """
                    UPDATE queue
                    SET service_duration_history =
                        array_append(
                            service_duration_history[GREATEST(cardinality(service_duration_history) - 18, 1):],
                            %s::double precision
                        )
                    WHERE queue_id = %s
                    """,
                    (duration, queue_id),
                )

        cur.execute(
            """
            UPDATE queue
            SET active = FALSE, pending_disable = FALSE
            WHERE queue_id = %s
              AND pending_disable
              AND NOT EXISTS (
                  SELECT 1 FROM customer
                  WHERE queue_id = %s AND status IN ('waiting', 'called', 'skipped')
              )
            """,
            (queue_id, queue_id),
        )
        conn.commit()

      return Customer(**customer, queue_code=queue_code, status="completed")

  def get_next_customer3(self, queue_code: str):
      queue_id = queueDAO().get_withcode_queue3(queue_code).queue_id
      cashe: Customer
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
        SELECT customer_id, queue_id, time
        FROM customer
        WHERE customer_id = (
          SELECT customer_id FROM customer
          WHERE queue_id = %s
          ORDER BY ticket_id
          LIMIT 1
        )
        """
        #set up query to make call to database
        cur.execute(query, (queue_id,))
        cashe = cur.fetchone()
        conn.commit()
      if cashe == None:
         return None
      next_customer = Customer(
          customer_id=cashe["customer_id"],
          time=cashe["time"],
          queue_code=queue_code,
      )
      return next_customer

  def set_next_customer3(self, next_customer: int, queue_code):
      queue_id = queueDAO().get_withcode_queue3(queue_code).queue_id
      with database_cursor(cursor_factory=DictCursor) as (conn, cur):
        query = """
        INSERT INTO next_customer
          (next_customer_id, queue_id, time)
        SELECT customer_id, queue_id, NOW()
        FROM customer
        WHERE customer_id = %s AND queue_id = %s
        FOR KEY SHARE
        ON CONFLICT (next_customer_id)
        DO UPDATE SET
          next_customer_id = EXCLUDED.next_customer_id,
          queue_id = EXCLUDED.queue_id,
          time = NOW()
        RETURNING next_customer_id, queue_id, time
        """
        #set up query to make call to database
        cur.execute(query, (next_customer, queue_id,))
        cashe = cur.fetchone()
        conn.commit()
      if cashe is None:
          return None

      next_customer = Customer(
          customer_id=cashe["next_customer_id"],
          queue_code=queue_code,
          time=cashe["time"]
      )
      #store and return entry just created in database
      return next_customer

  def get_time_remaning3(self, phone_number: str, queue_code: str):
    time_list: list[int]
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):
      query = """
      SELECT time_list FROM queue
      WHERE queue_code = %s
      """
      #set up query to make call to database
      cur.execute(query, (queue_code,))
      cashe = cur.fetchone()
      if cashe == None:
        raise HTTPException(status_code=404, detail="queue missing")
      time_list = cashe["time_list"]
      conn.commit()

    queue = queueDAO().get_active_withcode_queue3(queue_code)
    queue_id = queue.queue_id
    customer_list: list[Customer]
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):
      query = """
      SELECT * FROM customer
      WHERE queue_id = %s
      """
      #set up query to make call to database
      cur.execute(query, (queue_id,))
      customer_list = cur.fetchall()
      conn.commit()
    if customer_list == []:
      raise HTTPException(status_code=404, detail="queue empty")

    average_count = 0
    item_list_sum = datetime.timedelta(0)
    for time_waited in time_list:
       average_count += 1
       item_list_sum = item_list_sum + time_waited
    average_wait_time = time_waited / average_count
       
    customer_count = 0

    while True:
        customer_count += 1
        if customer_list[customer_count-1]["phone_number"] == phone_number:
            break
    return customer_count * average_wait_time