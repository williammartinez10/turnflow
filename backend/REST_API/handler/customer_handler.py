from backend.REST_API.DAO.customer_DAO import customerDAO, Customer
from backend.REST_API.DAO.queue_DAO import queueDAO
from backend.REST_API.handler.queue_handler import queueHandler
from fastapi import HTTPException
from backend.REST_API.DAO.staff_DAO import staffDAO
from backend.REST_API.DAO.staff_privilege_DAO import staff_privilegeDAO
import re


class customerHandler:
  def add_customer2(self, new_customer: Customer):
    # Validate required fields explicitly
    if not new_customer.phone_number and new_customer.phone_number is not None:
      raise HTTPException(status_code=401, detail="phone_number is required")
    if not new_customer.queue_code and new_customer.queue_code is not None:
      raise HTTPException(status_code=401, detail="queue_code is required")

    # 1. Validate phone_number (e.g., "799-466-8484")
    if not new_customer.phone_number or not re.fullmatch(
        r"\d{3}-\d{3}-\d{4}", new_customer.phone_number, re.ASCII
    ):
        raise HTTPException(status_code=400, detail="Invalid phone number")

    # 2. Validate queue_code (e.g., "ABC-123-45" -> 3 uppercase letters, 3 digits, 2 digits)
    if not new_customer.queue_code or not re.fullmatch(
        r"[A-Z]{3}-\d{3}-\d{2}", new_customer.queue_code, re.ASCII
    ):
      raise HTTPException(status_code=400, detail="Invalid queue code")

    queueDAO().get_withcode_queue3(new_customer.queue_code)
    dao = customerDAO()

    # Prevent another active ticket for the same phone number in this queue.
    if dao.has_active_ticket3(new_customer.queue_code, new_customer.phone_number):
      raise HTTPException(
        status_code=409,
        detail="You already have an active ticket in this queue. Please use Find My Ticket to view it."
      )

    return dao.add_customer3(new_customer)

  def get_ticket2(self, queue_code: str, ticket_number: int):
      return customerDAO().get_ticket3(queue_code, ticket_number)

  def list_customers2(self, queue_code: str, account: dict | None):
      # Check Queue ownership or Staff assignment before returning Customers.
      queueHandler().get_withcode_queue2(queue_code, account)

      customers = customerDAO().list_customers3(queue_code)
      if account and account.get("role") == "staff":
        return [customer for customer in customers if customer.status != "completed"]

      return customers

  # ===== Dashboard Statistics =====

  # Returns the number of active customers waiting in this admin's queues.
  def count_waiting_customers2(self, admin_id: int):
    return customerDAO().count_waiting_customers3(admin_id)

  # ===== End Dashboard Statistics =====

  def call_customer2(self, queue_code: str, account: dict | None):
    # Check Queue ownership or Staff assignment before calling a Customer.
    queueHandler().get_withcode_queue2(queue_code, account)

    return customerDAO().call_customer3(queue_code)

#  def pop_customer2(self, queue_code: str, account: dict | None):
#    if account is None:
#      raise HTTPException(status_code=401, detail="Not logged in.")
#
#    if account.get("role") != "staff" and account.get("role") != "admin":
#      raise HTTPException(status_code=403, detail="Staff or admin access required.")
#
#    staff_with_priv = staff_privilegeDAO().get_with_staff_privilege_staff_list3(queue_code)
#
#    if account["full_name"] not in staff_with_priv and account.get("role") != "admin":
#      raise HTTPException(status_code=403, detail="Staff missing privileges.")
#    result = customerDAO().pop_customer3(queue_code)
#    return {
#      "message": "Customer from queue " + queue_code + " successfully popped from queue",
#      "customer": result
#      }
# commented out for future storage

  def pop_customer2(self, queue_code: str, ticket_id: int):
    return customerDAO().pop_customer3(
      queue_code,
      ticket_id
    )
  
  def get_time_remaning2(self, phone_number: str, queue_code: str):
    if not phone_number:
      raise HTTPException(status_code=401, detail="phone_number is required")
    if not queue_code:
      raise HTTPException(status_code=401, detail="queue_code is required")

    if len(phone_number) < 12 or len(phone_number) > 12:
      raise HTTPException(status_code=401, detail="invalid phone number")
    
    if phone_number[3] != "-" or phone_number[7] != "-":
      raise HTTPException(status_code=401, detail="invalid phone number")
    
    if not phone_number[0:3].isdigit() or not phone_number[4:7].isdigit() or not phone_number[8:12].isdigit():
      raise HTTPException(status_code=401, detail="invalid phone number")

    return customerDAO().get_time_remaning3(phone_number, queue_code)

  def get_queue_estimate2(self, queue_code: str):
      return customerDAO().get_queue_estimate3(queue_code)

  def get_average_wait2(self, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")

    return customerDAO().get_average_wait3(account["admin_id"])

  def get_current_customer2(self, queue_code: str, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    # Retrieve the Queues assigned to the logged-in Staff member.
    assigned_queues = staffDAO().get_assigned_queues3(
      account["staff_id"],
      account["admin_id"]
    )

    # Verify that the requested Queue is assigned to this Staff member.
    selected_queue = next(
      (queue for queue in assigned_queues
       if queue["queue_code"] == queue_code),
      None
    )

    if selected_queue is None:
      raise HTTPException(status_code=403, detail="Queue not assigned to Staff.")

    return customerDAO().get_current_customer3(
      selected_queue["queue_id"],
      account["staff_id"]
    )

  def call_next_customer2(self, queue_code: str, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    return customerDAO().call_next_customer3(
      queue_code,
      account["staff_id"]
    )

  def start_service2(
      self,
      queue_code: str,
      ticket_id: int,
      account: dict | None
  ):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    return customerDAO().start_service3(
      queue_code,
      ticket_id,
      account["staff_id"]
    )

  def complete_customer2(
      self,
      queue_code: str,
      ticket_id: int,
      account: dict | None
  ):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    return customerDAO().complete_customer3(
      queue_code,
      ticket_id,
      account["staff_id"]
    )

  def no_show_customer2(
      self,
      queue_code: str,
      ticket_id: int,
      account: dict | None
  ):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    return customerDAO().no_show_customer3(
      queue_code,
      ticket_id,
      account["staff_id"]
    )

  def skip_customer2(
      self,
      queue_code: str,
      ticket_id: int,
      account: dict | None
  ):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "staff":
      raise HTTPException(status_code=403, detail="Staff access required.")

    return customerDAO().skip_customer3(
      queue_code,
      ticket_id,
      account["staff_id"]
    )

  def return_customer2(
      self,
      queue_code: str,
      ticket_id: int,
      return_token: str
  ):
    if not return_token or len(return_token) != 43:
      raise HTTPException(
        status_code=403,
        detail="Invalid return token."
      )

    return customerDAO().return_customer3(
      queue_code,
      ticket_id,
      return_token
    )
