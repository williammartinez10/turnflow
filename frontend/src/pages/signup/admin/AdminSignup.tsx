import "./AdminSignup.css";
import { useState, SyntheticEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import Header from "../../../components/Header/Header";
import PasswordInput from "../../../components/PasswordInput/PasswordInput";

/**
 * Displays admin signup with name, email, password, and organization-name inputs.
 * Applies browser validation, signs in after signup, and opens the dashboard.
 */
function AdminSignup() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [isFormValid, setIsFormValid] = useState(false);

  /**
   * Updates submit-button availability from all required inputs, including PasswordInput.
   * Each value must contain non-whitespace text and satisfy native browser constraints.
   *
   * @param e - A change or focus event within the form.
   */
  const updateFormValidity = (e: SyntheticEvent<HTMLFormElement>) => {
    const requiredInputs =
      e.currentTarget.querySelectorAll<HTMLInputElement>("input[required]");

    setIsFormValid(
      Array.from(requiredInputs).every(
        (input) => input.value.trim() !== "" && input.validity.valid
      )
    );
  };

  /**
   * Creates the account, then signs in using a session cookie and opens the dashboard.
   * Shows a login link if the account is created but automatic sign-in fails.
   *
   * @param e - The admin signup form submission event.
   */
  const handleSignup = async (e: SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault();

    const formData = new FormData(e.currentTarget);
    const apiBaseUrl =
      import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
    let accountCreated = false;

    setError("");
    setSuccess("");
    setIsLoading(true);

    try {
      const response = await fetch(`${apiBaseUrl}/database/admin/add_admin`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        // Map the form input names to the fields expected by the signup API.
        body: JSON.stringify({
          full_name: formData.get("full-name"),
          email: formData.get("email"),
          password: formData.get("password"),
          organization_name: formData.get("organization-name"),
        }),
      });

      if (!response.ok) {
        const data = await response.json();

        setError(
          typeof data.detail === "string"
            ? data.detail
            : "Could not create the account."
        );
        return;
      }

      accountCreated = true;

      // Sign in and let the browser store the session cookie.
      const loginResponse = await fetch(`${apiBaseUrl}/auth/login`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          email: String(formData.get("email") ?? "").trim().toLowerCase(),
          password: formData.get("password"),
        }),
      });

      if (!loginResponse.ok) {
        setSuccess("Account created. Please log in to continue.");
        return;
      }

      navigate("/admin/AdminDashboard", { replace: true });
    } catch {
      if (accountCreated) {
        setSuccess("Account created. Please log in to continue.");
      } else {
        setError("Could not create the account. Please try again.");
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="admin-signup-page">
      <Header />

      <main className="admin-signup-main">
        <div className="admin-signup-content">
          <h1 className="admin-signup-title">Sign Up as Admin</h1>

          <p className="admin-signup-description">
            Create an admin account to manage your organization.
          </p>

          <form
            className="admin-signup-form"
            onSubmit={handleSignup}
            onChange={updateFormValidity}
            onFocusCapture={updateFormValidity}
          >
            <label className="admin-signup-form-label" htmlFor="full-name">
              Full Name
            </label>

            <input
              className="admin-signup-form-input"
              id="full-name"
              name="full-name"
              type="text"
              placeholder="Enter your full name"
              pattern={String.raw`\s*\S+(?:\s+\S+)+\s*`}
              title="Enter your first and last name."
              required
              aria-describedby="full-name-hint"
            />

            <p id="full-name-hint" className="admin-signup-form-hint">
              Enter your first and last name.
            </p>

            <label className="admin-signup-form-label" htmlFor="email">
              Email
            </label>

            <input
              className="admin-signup-form-input"
              id="email"
              name="email"
              type="email"
              placeholder="Enter your email"
              pattern={String.raw`[^@\s]+@[^@\s]+\.[^@\s]+`}
              title="Enter an email address such as name@example.com."
              aria-describedby="email-hint"
              required
            />

            <p id="email-hint" className="admin-signup-form-hint">
              Enter an email address such as name@example.com.
            </p>

            <label className="admin-signup-form-label" htmlFor="password">
              Password
            </label>

            <PasswordInput
              className="admin-signup-form-input"
              id="password"
              name="password"
              placeholder="Enter your password"
              showRequirements
              required
            />

            <label className="admin-signup-form-label" htmlFor="organization-name">
              Organization Name
            </label>

            <input
              className="admin-signup-form-input"
              id="organization-name"
              name="organization-name"
              type="text"
              placeholder="Enter your organization name"
              required
            />

            {error && (
              <p role="alert" style={{ color: "#FF2C2C", textAlign: "center" }}>
                {error}
              </p>
            )}
            {success && (
              <p role="status">
                {success} <Link to="/login">Log In</Link>
              </p>
            )}

            <p className="screen-reader-only" role="status" aria-atomic="true">
              {isLoading ? "Creating your admin account. Please wait." : ""}
            </p>

            <button
              className="admin-signup-form-button"
              type="submit"
              disabled={isLoading || !isFormValid}
            >
              {isLoading ? "Creating Account..." : "Create Admin Account"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}

export default AdminSignup;