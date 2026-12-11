// Page-specific styling for the Staff Access page.
import "./StaffAccess.css";

// Reuses the shared website header.
import Header from "../../components/Header/Header";
import { useEffect, useState } from "react";

// Defines the information retrieved for each Staff member.
type StaffMember = {
    staff_id: number;
    full_name: string;
    email: string;
    active: boolean;
};

// Defines the information retrieved for each Queue.
type Queue = {
    queue_id: number;
    queue_name: string;
    queue_code: string;
    active: boolean;
};

function StaffAccess() {

    // ===== Staff Access State =====

    // Stores the Staff members belonging to the Admin's organization.
    const [staffList, setStaffList] = useState<StaffMember[]>([]);

    // Stores the Queues belonging to the Admin's organization.
    const [queueList, setQueueList] = useState<Queue[]>([]);

    // Maps each Staff ID to its assigned Queue IDs.
    const [assignedQueues, setAssignedQueues] = useState<Record<number, number[]>>({});

    // ===== Staff Access Initialization =====

    // Retrieves Staff members, Queues, and existing assignments when the page loads.
    useEffect(() => {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        // Retrieves the Staff members belonging to the authenticated Admin.
        async function loadStaff() {
            const response = await fetch(
                `${apiBaseUrl}/database/staff/get_staff_list`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();
            setStaffList(data);

            // Retrieves the existing Queue assignments for each Staff member.
            data.forEach((staff: StaffMember) => {
                void loadAssignedQueues(staff.staff_id);
            });
        }

        // Retrieves the Queues available for Staff assignment.
        async function loadQueues() {
            const response = await fetch(
                `${apiBaseUrl}/database/queue/get_queue_list`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();
            setQueueList(data);
        }

        // Retrieves the Queues currently assigned to a specific Staff member.
        async function loadAssignedQueues(staffId: number) {
            const response = await fetch(
                `${apiBaseUrl}/database/staff/get_assigned_queues/${staffId}`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const data = await response.json();

            // Stores the assigned Queue IDs while preserving other Staff assignments.
            setAssignedQueues((current) => ({
                ...current,
                [staffId]: data.map((queue: Queue) => queue.queue_id),
            }));
        }

        void loadStaff();
        void loadQueues();
    }, []);

    // ===== Queue Assignment Management =====

    // Assigns or unassigns a Queue based on its current assignment status.
    async function changeQueueAssignment(
        staffId: number,
        queueId: number,
        currentlyAssigned: boolean
    ) {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        // Selects the appropriate endpoint for the requested assignment change.
        const endpoint = currentlyAssigned
            ? "/database/staff/unassign_queue"
            : "/database/staff/assign_queue";

        // Sends a DELETE request to unassign or a POST request to assign a Queue.
        const response = await fetch(
            `${apiBaseUrl}${endpoint}?staff_id=${staffId}&queue_id=${queueId}`,
            {
                method: currentlyAssigned ? "DELETE" : "POST",
                credentials: "include",
            }
        );

        // Display the reason an assignment change was rejected.
        if (!response.ok) {
            const error = await response.json().catch(() => null);

            alert(error?.detail || "Could not change queue assignment.");
            return;
        }

        // Updates the local assignments only after successful backend confirmation.
        setAssignedQueues((current) => {
            const currentQueues = current[staffId] ?? [];

            return {
                ...current,
                [staffId]: currentlyAssigned
                    ? currentQueues.filter((id) => id !== queueId)
                    : [...currentQueues, queueId],
            };
        });
    }

    // ===== Staff Access Interface =====

    return (
        <div className="staff-access-page">
            <Header />

            <main className="staff-access-main">
                <section className="staff-access-content">
                    <h1>Staff Access</h1>

                    {/* ===== Staff List ===== */}

                    {/* Displays registered Staff members or an empty list message. */}
                    {staffList.length === 0 ? (
                        <p>No staff members found.</p>
                    ) : (
                        staffList.map((staff) => (
                            <div
                                className="staff-access-row"
                                key={staff.staff_id}
                            >

                                {/* Displays the Staff member's name and email. */}
                                <div>
                                    <strong>{staff.full_name}</strong>
                                    <p>{staff.email}</p>
                                </div>

                                {/* Displays the Staff member's availability status. */}
                                <div className="staff-access-status">
                                    <span className={staff.active ? "is-active" : ""}>
                                        {staff.active ? "Active" : "Inactive"}
                                    </span>
                                </div>

                                {/* ===== Staff Queue Assignments ===== */}
                                <div className="staff-access-queues">
                                    <strong>Assigned Queues</strong>

                                    {/* Displays available Queues or an empty list message. */}
                                    {queueList.length === 0 ? (
                                        <p>No queues available.</p>
                                    ) : (
                                        queueList.map((queue) => {

                                            // Determines whether the Queue is assigned to this Staff member.
                                            const isAssigned =
                                                assignedQueues[staff.staff_id]?.includes(queue.queue_id) ?? false;

                                            return (
                                                <label
                                                    className="staff-access-queue-option"
                                                    key={queue.queue_id}
                                                >

                                                    {/* Allows the Admin to assign or unassign the Queue. */}
                                                    <input
                                                        type="checkbox"
                                                        checked={isAssigned}
                                                        onChange={() =>
                                                            void changeQueueAssignment(
                                                                staff.staff_id,
                                                                queue.queue_id,
                                                                isAssigned
                                                            )
                                                        }
                                                    />

                                                    <span>{queue.queue_name}</span>
                                                </label>
                                            );
                                        })
                                    )}
                                </div>
                            </div>
                        ))
                    )}
                </section>
            </main>
        </div>
    );
}

export default StaffAccess;