from backend.REST_API.dbpool import database_cursor
from backend.REST_API.ticket_status import notify_canceled
from pydantic import BaseModel
from typing import Optional
from psycopg2.extras import DictCursor
from fastapi import HTTPException

class Service(BaseModel):
    service_id: Optional[int] = None
    service_name: str
    description: Optional[str] = None
    active: bool = True
    estimated_duration: int = 0
    admin_id: Optional[int] = None


class serviceDAO:
    def add_service3(self, new_service: Service):
        with database_cursor(cursor_factory=DictCursor) as (conn, cur):

          query = """
                  INSERT INTO service
                      (service_name, description, active, estimated_duration, admin_id)
                  VALUES (%s, %s, %s, %s, %s)
                  RETURNING service_id \
                  """

          cur.execute(query, (
              new_service.service_name,
              new_service.description,
              new_service.active,
              new_service.estimated_duration,
              new_service.admin_id
          ))

          cashe = cur.fetchone()
          new_service.service_id = cashe[0]

          conn.commit()

        return new_service

    def get_service_list3(self, admin_id: int):
        service_list: list[Service] = []

        with database_cursor(cursor_factory=DictCursor) as (conn, cur):

          query = """
                  SELECT
                      service_id,
                      service_name,
                      description,
                      active,
                      estimated_duration,
                      admin_id
                  FROM service
                  WHERE admin_id = %s
                  ORDER BY service_id \
                  """

          cur.execute(query, (admin_id,))

          for row in cur:
              service_list.append(Service(**row))


        return service_list

    # ===== Service Editing =====

    def update_service3(self, updated_service: Service):
        with database_cursor(cursor_factory=DictCursor) as (conn, cur):

          # Get the Service's current name and status.
          cur.execute(
              """
              SELECT service_name, active
              FROM service
              WHERE service_id = %s
                AND admin_id = %s
              """,
              (
                  updated_service.service_id,
                  updated_service.admin_id
              )
          )

          current_service = cur.fetchone()

          if current_service is None:

              raise HTTPException(
                  status_code=404,
                  detail="Service not found."
              )

          name_is_changing = (
                  current_service["service_name"] != updated_service.service_name
          )

          if name_is_changing:
              cur.execute(
                  """
                  SELECT EXISTS (
                      SELECT 1
                      FROM queue
                      WHERE service_id = %s
                        AND admin_id = %s
                        AND (
                          active = TRUE
                              OR pending_disable = TRUE
                          )
                  )
                  """,
                  (
                      updated_service.service_id,
                      updated_service.admin_id
                  )
              )

              has_running_queues = cur.fetchone()[0]

          # Service must be Disabled before changing its name.
          if name_is_changing and (
                  current_service["active"] is True
                  or has_running_queues is True
          ):

              raise HTTPException(
                  status_code=409,
                  detail="Service and all of its queues must be disabled before changing its name."
              )

          query = """
                  UPDATE service
                  SET
                      service_name = %s,
                      description = %s,
                      estimated_duration = %s
                  WHERE service_id = %s
                    AND admin_id = %s
                  RETURNING * \
                  """

          cur.execute(query, (
              updated_service.service_name,
              updated_service.description,
              updated_service.estimated_duration,
              updated_service.service_id,
              updated_service.admin_id
          ))

          cashe = cur.fetchone()

          conn.commit()

        if cashe is None:
            raise HTTPException(
                status_code=404,
                detail="Service not found."
            )

        return Service(**cashe)

    # ===== End Service Editing =====

    def set_service_active3(
            self,
            service_id: int,
            admin_id: int,
            make_active: bool
    ):
        canceled_tickets = []

        with database_cursor(cursor_factory=DictCursor) as (conn, cur), conn:
            # Update the Service owned by this Admin.
            cur.execute("""
                UPDATE service
                SET active = %s
                WHERE service_id = %s
                  AND admin_id = %s
                RETURNING *
            """, (
                make_active,
                service_id,
                admin_id
            ))

            cashe = cur.fetchone()

            if cashe is None:
                raise HTTPException(
                    status_code=404,
                    detail="Service not found."
                )

            if not make_active:

                # Lock all Queues belonging to this Service.
                cur.execute("""
                    SELECT queue_id, queue_code
                    FROM queue
                    WHERE service_id = %s
                      AND admin_id = %s
                    ORDER BY queue_id
                    FOR UPDATE
                """, (service_id, admin_id))

                queues = cur.fetchall()

                for queue in queues:
                    queue_id = queue["queue_id"]
                    queue_code = queue["queue_code"]

                    # Remove references to skipped Customers from next_customer.
                    cur.execute("""
                        DELETE FROM next_customer
                        WHERE next_customer_id IN (
                            SELECT customer_id
                            FROM customer
                            WHERE queue_id = %s
                              AND status = 'skipped'
                        )
                    """, (queue_id,))

                    # Delete skipped tickets and retrieve their ticket identities.
                    cur.execute("""
                        DELETE FROM customer
                        WHERE queue_id = %s
                          AND status = 'skipped'
                        RETURNING ticket_id
                    """, (queue_id,))

                    # Collect canceled tickets across all affected Queues.
                    canceled_tickets.extend(
                        (queue_code, ticket["ticket_id"])
                        for ticket in cur.fetchall()
                    )

                    # Check for remaining eligible Customers.
                    cur.execute("""
                        SELECT EXISTS (
                            SELECT 1
                            FROM customer
                            WHERE queue_id = %s
                              AND status IN (
                                  'waiting',
                                  'called',
                                  'attending'
                              )
                        )
                    """, (queue_id,))

                    has_active_tickets = cur.fetchone()[0]

                    # Disable immediately or allow service to finish.
                    cur.execute("""
                        UPDATE queue
                        SET active = %s,
                            pending_disable = %s
                        WHERE queue_id = %s
                    """, (
                        has_active_tickets,
                        has_active_tickets,
                        queue_id
                    ))

        # Notify affected Customers after the transaction succeeds.
        for queue_code, ticket_id in canceled_tickets:
            notify_canceled(queue_code, ticket_id)

        return Service(**cashe)

    def delete_service3(self, service_id: int, admin_id: int):
        with database_cursor(cursor_factory=DictCursor) as (conn, cur):

          # Service must exist, belong to this Admin, and already be Disabled.
          cur.execute(
              """
              SELECT service_id
              FROM service
              WHERE service_id = %s
                AND admin_id = %s
                AND active = FALSE
              """,
              (service_id, admin_id)
          )

          service = cur.fetchone()

          if service is None:

              raise HTTPException(
                  status_code=409,
                  detail="Service must be disabled before it can be deleted."
              )

          # Do not delete a Service while Queues still belong to it.
          cur.execute(
              """
              SELECT COUNT(*)
              FROM queue
              WHERE service_id = %s
                AND admin_id = %s
              """,
              (service_id, admin_id)
          )

          queue_count = cur.fetchone()[0]

          if queue_count > 0:

              raise HTTPException(
                  status_code=409,
                  detail="Delete or reassign this service's queues first."
              )

          cur.execute(
              """
              DELETE FROM service
              WHERE service_id = %s
                AND admin_id = %s
              RETURNING *
              """,
              (service_id, admin_id)
          )

          cashe = cur.fetchone()

          conn.commit()

        return Service(**cashe)
