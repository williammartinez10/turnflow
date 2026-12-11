from backend.REST_API.dbpool import database_cursor
from pydantic import BaseModel
from typing import Optional
from psycopg2.extras import DictCursor
from fastapi import HTTPException


class Staff(BaseModel):
  staff_id: Optional[int] = None
  full_name: str
  email: str
  password: str
  admin_id: Optional[int] = None
  invitation_code: Optional[str] = None
  active: Optional[bool] = False


class Staff_and_old(BaseModel):
  full_name: str
  email: str
  email_old: str
  password: str
  password_old: str
  organization_name: str


class staffDAO:
  def add_staff3(self, new_staff: Staff, password_hash: str):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):
      query = """
      INSERT INTO staff
      (full_name, email, password, admin_id)
      VALUES (%s, %s, %s, %s)
      RETURNING staff_id, full_name, email, admin_id
      """
      # Store the password hash supplied by the signup handler.
      cur.execute(query, (
        new_staff.full_name,
        new_staff.email,
        password_hash,
        new_staff.admin_id,
      ))
      cashe = cur.fetchone()
      conn.commit()
    return dict(cashe)

  def get_staff3(self, email: str):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):
      query = """
      SELECT staff.staff_id, staff.full_name, staff.email, staff.password, staff.admin_id, staff.active, admin.organization_name
      FROM staff
      JOIN admin
      ON staff.admin_id = admin.admin_id
      WHERE staff.email = %s
      """
      # The handler verifies the stored hash against the entered password.
      cur.execute(query, (email,))
      cashe = cur.fetchone()
      conn.commit()
    return dict(cashe) if cashe is not None else None

  # Deletes Staff without interrupting ongoing Customer service.
  def delete_staff3(self, staff: Staff, admin_id: int):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur), conn:

      # Verify ownership and lock the Staff record.
      cur.execute("""
          SELECT staff_id
          FROM staff
          WHERE staff_id = %s
            AND admin_id = %s
          FOR UPDATE
      """, (staff.staff_id, admin_id))

      if cur.fetchone() is None:
        raise HTTPException(
          status_code=404,
          detail="Staff not found."
        )

      # Prevent deletion while the Staff is handling a Customer.
      cur.execute("""
          SELECT customer_id
          FROM customer
          WHERE staff_id = %s
            AND status IN ('called', 'attending')
      """, (staff.staff_id,))

      if cur.fetchone() is not None:
        raise HTTPException(
          status_code=409,
          detail="Staff cannot be deleted while handling a customer."
        )

      # Delete the Staff account belonging to this Admin.
      cur.execute("""
          DELETE FROM staff
          WHERE staff_id = %s
            AND admin_id = %s
          RETURNING staff_id, full_name, email
      """, (staff.staff_id, admin_id))

      result = cur.fetchone()

    return dict(result)

  # Updates Staff availability without interrupting ongoing Customer service.
  def set_active3(self, staff_id: int, active: bool):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur), conn:

      # Lock the Staff to prevent conflicts with Call Next.
      cur.execute("""
          SELECT staff_id
          FROM staff
          WHERE staff_id = %s
          FOR UPDATE
      """, (staff_id,))

      if cur.fetchone() is None:
        raise HTTPException(
          status_code=404,
          detail="Staff not found."
        )

      # Prevent becoming inactive while handling a Customer.
      if not active:
        cur.execute("""
            SELECT customer_id
            FROM customer
            WHERE staff_id = %s
              AND status IN ('called', 'attending')
        """, (staff_id,))

        if cur.fetchone() is not None:
          raise HTTPException(
            status_code=409,
            detail="Finish handling the current customer before becoming inactive."
          )

      # Update the Staff member's availability.
      cur.execute("""
          UPDATE staff
          SET active = %s
          WHERE staff_id = %s
          RETURNING staff_id, active
      """, (active, staff_id))

      result = cur.fetchone()

    return dict(result)

  def get_staff_list3(self, admin_id: int):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):

      query = """
              SELECT
                staff_id,
                full_name,
                email,
                active
              FROM staff
              WHERE admin_id = %s
              ORDER BY full_name \
              """

      cur.execute(query, (admin_id,))
      results = cur.fetchall()

    return [dict(row) for row in results]

  def assign_queue3(
          self,
          staff_id: int,
          queue_id: int,
          admin_id: int
  ):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):

      query = """
              INSERT INTO staff_queue_assignment (staff_id, queue_id)
              SELECT staff.staff_id, queue.queue_id
              FROM staff, queue
              WHERE staff.staff_id = %s
                AND staff.admin_id = %s
                AND queue.queue_id = %s
                AND queue.admin_id = %s
              ON CONFLICT (staff_id, queue_id) DO NOTHING
              RETURNING staff_id, queue_id \
              """

      cur.execute(query, (
        staff_id,
        admin_id,
        queue_id,
        admin_id,
      ))

      result = cur.fetchone()

      conn.commit()

    if result is None:
      raise HTTPException(
        status_code=404,
        detail="Staff or queue not found, or queue is already assigned."
      )

    return dict(result)

  def unassign_queue3(
          self,
          staff_id: int,
          queue_id: int,
          admin_id: int
  ):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur), conn:
      # Lock the Staff to prevent conflicts with Call Next.
      cur.execute("""
          SELECT staff_id
          FROM staff
          WHERE staff_id = %s
            AND admin_id = %s
          FOR UPDATE
      """, (staff_id, admin_id))

      if cur.fetchone() is None:
        raise HTTPException(
          status_code=404,
          detail="Staff not found."
        )

      # Verify that the Queue assignment belongs to this Admin.
      cur.execute("""
          SELECT staff_queue_assignment.staff_id
          FROM staff_queue_assignment
          JOIN queue USING (queue_id)
          WHERE staff_id = %s
            AND queue_id = %s
            AND queue.admin_id = %s
      """, (staff_id, queue_id, admin_id))

      if cur.fetchone() is None:
        raise HTTPException(
          status_code=404,
          detail="Assignment not found."
        )

      # Prevent removing a Queue while the Staff is handling a Customer.
      cur.execute("""
          SELECT customer_id
          FROM customer
          WHERE staff_id = %s
            AND queue_id = %s
            AND status IN ('called', 'attending')
      """, (staff_id, queue_id))

      if cur.fetchone() is not None:
        raise HTTPException(
          status_code=409,
          detail="Staff is currently serving a customer in this queue."
        )

      cur.execute("""
          DELETE FROM staff_queue_assignment
          WHERE staff_id = %s
            AND queue_id = %s
          RETURNING staff_id, queue_id
      """, (staff_id, queue_id))

      result = cur.fetchone()

      if result is None:
        raise HTTPException(
          status_code=404,
          detail="Assignment not found."
        )

      return dict(result)

  def get_assigned_queues3(
          self,
          staff_id: int,
          admin_id: int
  ):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur):

      query = """
              SELECT
                queue.queue_id,
                queue.queue_name,
                queue.queue_code,
                queue.active,
                queue.pending_disable,
                (
                  SELECT COUNT(*)
                  FROM customer
                  WHERE customer.queue_id = queue.queue_id
                    AND customer.status = 'waiting'
                ) AS waiting_count,
                (
                  SELECT customer.ticket_id
                  FROM customer
                  WHERE customer.queue_id = queue.queue_id
                    AND customer.status = 'waiting'
                  ORDER BY customer.ticket_id, customer.customer_id
                  LIMIT 1
                ) AS next_ticket
              FROM staff_queue_assignment
                     JOIN queue
                          ON staff_queue_assignment.queue_id = queue.queue_id
                     JOIN staff
                          ON staff_queue_assignment.staff_id = staff.staff_id
              WHERE staff.staff_id = %s
                AND staff.admin_id = %s
                AND queue.admin_id = %s
              ORDER BY queue.queue_name \
              """

      cur.execute(query, (
        staff_id,
        admin_id,
        admin_id,
      ))

      results = cur.fetchall()

    return [dict(row) for row in results]

  def update_staff3(self, updated: Staff_and_old, staff_id: int, admin_id: int,
                    old_password_hash: str, new_password_hash: str):
    with database_cursor(cursor_factory=DictCursor) as (conn, cur), conn:
      cur.execute("""
        UPDATE staff
        SET full_name = %s, email = %s, password = %s
        WHERE staff_id = %s AND admin_id = %s AND email = %s AND password = %s
        RETURNING staff_id, full_name, email, admin_id, active
      """, (
        updated.full_name,
        updated.email,
        new_password_hash,
        staff_id,
        admin_id,
        updated.email_old,
        old_password_hash,
      ))
      result = cur.fetchone()
      if result is None:
        raise HTTPException(status_code=409, detail="Account changed. Retry the update.")
      return dict(result)

  def count_active_staff3(self, admin_id: int):
    with database_cursor() as (_, cur):
      cur.execute("""
        SELECT COUNT(*)
        FROM staff
        WHERE admin_id = %s
          AND active = TRUE
      """, (admin_id,))
      return cur.fetchone()[0]
