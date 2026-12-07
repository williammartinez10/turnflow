// Page-specific styling for the Staff Dashboard
import "./StaffDashboard.css";

// Reuses the shared website header
import Header from "../../components/Header/Header";

// Enables navigation between pages without reloading the website.
import { Link } from "react-router-dom";

// Defines the information retrieved for each assigned Queue.
type AssignedQueue = {
    queue_id: number;
    queue_name: string;
    queue_code: string;
    active: boolean;
    waiting_count: number;
};

import { useEffect, useState } from "react";

function StaffDashboard() {

    // ===== Dashboard State =====

    // Stores the organization associated with the logged-in Staff member.
    const [organizationName, setOrganizationName] = useState("Loading...");

    // Stores the Staff member's current availability status.
    const [isActive, setIsActive] = useState(false);

    // Stores the Queues assigned to the Staff member by the Admin.
    const [assignedQueues, setAssignedQueues] = useState<AssignedQueue[]>([]);

    // ===== Dashboard Initialization =====

    // Retrieves Staff information and Queue assignments when the page loads.
    useEffect(() => {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        // Retrieves information from the authenticated Staff account.
        async function loadCurrentStaff() {
            const response = await fetch(
                `${apiBaseUrl}/auth/get_current_account`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const account = await response.json();

            // Updates the organization name and Staff availability.
            setOrganizationName(account.organization_name);
            setIsActive(account.active);
        }

        // Retrieves the Queues assigned to the logged-in Staff member.
        async function loadAssignedQueues() {
            const response = await fetch(
                `${apiBaseUrl}/database/staff/get_my_assigned_queues`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();
            setAssignedQueues(data);
        }

        void loadCurrentStaff();
        void loadAssignedQueues();
    }, []);

    // ===== Staff Availability Management =====

    // Allows the Staff member to switch between Active and Inactive status.
    async function changeActiveStatus() {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        // Requests the opposite of the current availability status.
        const response = await fetch(
            `${apiBaseUrl}/database/staff/set_active?active=${!isActive}`,
            {
                method: "PUT",
                credentials: "include",
            }
        );

        // Display the reason a Staff status change was rejected.
        if (!response.ok) {
            const error = await response.json().catch(() => null);

            alert(error?.detail || "Could not change staff status.");
            return;
        }

        // Updates the displayed status after confirmation from the backend.
        const data = await response.json();
        setIsActive(data.active);
    }

    // ===== Dashboard Interface =====

    return (
        <div className="staff-dashboard-page">
            <Header />

            <main className="staff-dashboard-main">
                <section className="staff-dashboard-content">

                    <h1 className="staff-dashboard-title">
                        Staff Dashboard
                    </h1>

                    {/* ===== Organization Information ===== */}

                    {/* Displays the organization associated with the Staff account. */}
                    <section className="staff-organization">
                        <h2>Organization</h2>

                        <p className="staff-organization-name">
                            {organizationName}
                        </p>
                    </section>

                    {/* ===== Staff Availability ===== */}

                    {/* Displays and allows modification of the Staff member's availability. */}
                    <section className="staff-status-section">
                        <h2>Status</h2>

                        <p>
                            Current status:{" "}
                            <strong>{isActive ? "Active" : "Inactive"}</strong>
                        </p>

                        <button
                            type="button"
                            onClick={changeActiveStatus}
                        >
                            {isActive ? "Set Inactive" : "Set Active"}
                        </button>
                    </section>

                    {/* ===== Assigned Queues ===== */}

                    {/* Displays the Queues assigned to the Staff member. */}
                    <section className="staff-assigned-section">
                        <h2>Assigned queues</h2>

                        <div className="staff-assigned-list">

                            {/* Displays a message when no Queues are assigned. */}
                            {assignedQueues.length === 0 ? (
                                <p className="staff-no-assignments">
                                    No queues assigned yet.
                                </p>
                            ) : (
                                // Displays each assigned Queue with its waiting Customer count.
                                // Selecting a Queue opens its corresponding Queue Console.
                                assignedQueues.map((queue) => (
                                    <Link
                                        to={`/staff/queue-console/${queue.queue_id}`}
                                        className="staff-assigned-row"
                                        key={queue.queue_id}
                                    >
                                      <span>{queue.queue_name}</span>
                                      <span>{queue.waiting_count} waiting</span>
                                    </Link>
                                ))
                            )}
                        </div>
                    </section>

                    <p className="staff-dashboard-note">
                        Only assigned queues are visible.
                    </p>

                </section>
            </main>
        </div>
    );
}

export default StaffDashboard;
