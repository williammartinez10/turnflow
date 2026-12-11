from backend.REST_API.DAO.admin_DAO import adminDAO, Admin, Admin_and_old
from backend.REST_API.DAO.staff_DAO import staffDAO
from fastapi import HTTPException
from pwdlib import PasswordHash
import re
import unicodedata
import secrets


password_hash = PasswordHash.recommended()
#password_hash.hash("Pa2sword")

class adminHandler:
  def add_admin2(self, new_admin: Admin):
    """
    Validate signup data and create an admin account with a password hash.
    
    Normalize the name and email, check required fields and signup formats,
    enforce password rules, and reject emails registered under either role.
    The original password value is hashed without trimming or normalizing it.
    """
    new_admin.full_name = new_admin.full_name.strip()
    new_admin.email = new_admin.email.strip().lower()
    new_admin.organization_name = new_admin.organization_name.strip()

    dao = adminDAO()
    # Validate required fields explicitly
    if not new_admin.full_name:
      raise HTTPException(status_code=400, detail="full_name is required")

    if not new_admin.email:
      raise HTTPException(status_code=400, detail="email is required")

    if not new_admin.password.strip():
      raise HTTPException(status_code=400, detail="password is required")

    if not new_admin.organization_name:
      raise HTTPException(status_code=400, detail="organization_name is required")

    # Check for at least two name parts; this validates format, not identity.
    if len(new_admin.full_name.split()) < 2:
      raise HTTPException(status_code=400, detail="Enter your first and last name.")

    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", new_admin.email) is None:
      raise HTTPException(status_code=400, detail="Enter an email address such as name@example.com.")

    password = new_admin.password
    # Match the frontend Unicode categories: Lu (uppercase), Nd (digit),
    # and P/S (punctuation or symbol). Spaces do not satisfy the symbol rule.
    password_categories = [unicodedata.category(character) for character in password]

    if (len(password) < 8 or 
        "Lu" not in password_categories or 
        "Nd" not in password_categories or 
        not any(category.startswith(("P", "S")) for category in password_categories
      )
    ):
      raise HTTPException(
        status_code=400,
        detail=(
          "Password must contain at least 8 characters, "
          "an uppercase letter, a number, and a symbol."
        )
      )

    # Check both account types because they share the login form.
    if (
      dao.get_admin3(new_admin.email) is not None
      or staffDAO().get_staff3(new_admin.email) is not None
    ):
      raise HTTPException(
        status_code=409,
        detail="Email is already registered."
      )

    # Hash the password before storing it in the database.
    hashed_password = password_hash.hash(new_admin.password)
    return dao.add_admin3(new_admin, hashed_password)

  def get_admin2(self, email: str, password: str):
    """
    Verify credentials and return a admin account without its password hash.
    
    Return None when the account is absent or the password does not match.
    The added role identifies the account for the login/session response.
    """
    account = adminDAO().get_admin3(email.strip().lower())

    if account is None:
      return None

    # Verify the entered password against the stored hash.
    if not password_hash.verify(password, account["password"]):
      return None

    del account["password"]
    account["role"] = "admin"
    return account

  def delete_admin2(self, admin: Admin, account: dict | None):

    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")

    if admin.admin_id is None:
      raise HTTPException(status_code=400, detail="admin_id is required")

    result = adminDAO().delete_admin3(admin)
    return {
      "message": "Admin " + result["email"] + " successfully deleted",
      "admin": result
    }

  def update_admin2(self, updated_admin: Admin_and_old, account: dict | None):
    # Require an Admin session.

    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")

    if not updated_admin.email_old:
      raise HTTPException(status_code=400, detail="old email is required")

    if not updated_admin.password_old:
      raise HTTPException(status_code=400, detail="old password is required")

    return adminDAO().update_queue3(updated_admin)

  def generate_invitation_code2(self, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")
  
    invitation_code = secrets.token_hex(4).upper()

    return adminDAO().set_invitation_code3(
      account["admin_id"],
      invitation_code
    )

  def generate_invitation_code2(self, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")

    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")

    invitation_code = secrets.token_hex(4).upper()

    return adminDAO().set_invitation_code3(
      account["admin_id"],
      invitation_code
    )

  def validate_invitation_code2(self, invitation_code: str):
    invitation_code = invitation_code.strip().upper()

    if not invitation_code:
      raise HTTPException(
        status_code=400,
        detail="Invitation code is required."
      )

    admin = adminDAO().get_admin_by_invitation_code3(invitation_code)

    if admin is None:
      raise HTTPException(
        status_code=404,
        detail="Invalid invitation code."
      )

    return admin

  def update_admin2(self, updated: Admin_and_old, account: dict | None):
    if account is None:
      raise HTTPException(status_code=401, detail="Not logged in.")
    if account.get("role") != "admin":
      raise HTTPException(status_code=403, detail="Admin access required.")

    updated.full_name = updated.full_name.strip()
    updated.email = updated.email.strip().lower()
    updated.email_old = updated.email_old.strip().lower()

    updated.organization_name = updated.organization_name.strip()
    if not updated.organization_name:
      raise HTTPException(status_code=400, detail="Organization is required.")

    if len(updated.full_name.split()) < 2:
      raise HTTPException(status_code=400, detail="Enter your first and last name.")
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", updated.email) is None:
      raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if not updated.email_old or not updated.password_old:
      raise HTTPException(status_code=400, detail="Current email and password are required.")

    password = updated.password
    categories = [unicodedata.category(character) for character in password]
    if (
      len(password) < 8
      or "Lu" not in categories
      or "Nd" not in categories
      or not any(category.startswith(("P", "S")) for category in categories)
    ):
      raise HTTPException(
        status_code=400,
        detail="Password must contain at least 8 characters, an uppercase letter, a number, and a symbol."
      )

    dao = adminDAO()
    current = dao.get_admin3(updated.email_old)
    if current is None:
      raise HTTPException(status_code=401, detail="Invalid current email or password.")
    if current["admin_id"] != account.get("admin_id"):
      raise HTTPException(status_code=403, detail="Admin account is outside your access.")
    if not password_hash.verify(updated.password_old, current["password"]):
      raise HTTPException(status_code=401, detail="Invalid current email or password.")

    if updated.email != updated.email_old and (
      dao.get_admin3(updated.email) is not None
      or staffDAO().get_staff3(updated.email) is not None
    ):
      raise HTTPException(status_code=409, detail="Email is already registered.")

    return dao.update_admin3(
      updated,
      current["admin_id"],
      current["password"],
      password_hash.hash(password),
    )