// Page-specific styling for the Services & Queues page.
import "./Services_Queues.css";
// Reuses the shared website header.
import Header from "../../components/Header/Header";
// React hooks for component state and effects.
import { useEffect, useState } from "react";
// Renders QR codes that link to Customer registration information.
import { QRCodeCanvas } from "qrcode.react";

// ===== Data Types =====

// Defines the Service information used by the management interface.
type Service = {
    serviceId: number;
    name: string;
    description: string;
    active: boolean;
    estimatedDuration: number;
    currentWait: number;
};

// Defines the Queue information used by the management interface.
type Queue = {
    name: string;
    queueCode: string;
    prefix: string;
    description: string;
    serviceName: string;
    serviceId: number | null;
    active: boolean;
    pendingDisable: boolean;
    currentWait: number;
    peopleWaiting: number;

};

function Services_Queues() {

    // ===== Services & Queues State =====

    // Stores the Service list and temporary values for creation and editing.
    const [showNewService, setShowNewService] = useState(false);
    const [newServiceName, setNewServiceName] = useState("");
    const [newServiceDescription, setNewServiceDescription] = useState("");
    const [services, setServices] = useState<Service[]>([]);
    const [editingIndex, setEditingIndex] = useState<number | null>(null);
    const [editName, setEditName] = useState("");
    const [editDuration, setEditDuration] = useState(0);
    const [editDescription, setEditDescription] = useState("");

    // Stores the Queue list and temporary values for Queue creation.
    const [showNewQueue, setShowNewQueue] = useState(false);
    const [newQueueName, setNewQueueName] = useState("");
    const [newQueuePrefix, setNewQueuePrefix] = useState("");
    const [newQueueDescription, setNewQueueDescription] = useState("");
    const [newQueueServiceId, setNewQueueServiceId] = useState<number | null>(null);
    const [newQueueActive, setNewQueueActive] = useState(true);
    const [queues, setQueues] = useState<Queue[]>([]);

    // Stores temporary values for the selected Queue during editing.
    const [editingQueueIndex, setEditingQueueIndex] = useState<number | null>(null);
    const [editQueueName, setEditQueueName] = useState("");
    const [editQueuePrefix, setEditQueuePrefix] = useState("");
    const [editQueueDescription, setEditQueueDescription] = useState("");
    const [editQueueServiceId, setEditQueueServiceId] = useState<number | null>(null);


    // Stores operation feedback for the screen reader status region.
    const [statusMessage, setStatusMessage] = useState("");

    // Stores the live waiting-time estimates for individual Queues.
    const [queueEstimates, setQueueEstimates] =
        useState<Record<string, number | null>>({});


    // ===== Edit Form Focus Management =====

    // Focuses the first editable Service field and restores focus when editing ends.
    useEffect(() => {
        if (editingIndex === null) return;

        const trigger = document.activeElement;
        document.querySelector<HTMLInputElement>(
            ".services-edit-form-top input:not(:disabled)"
        )?.focus();

        return () => {
            if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
        };
    }, [editingIndex]);

    // Focuses the first editable Queue field and restores focus when editing ends.
    useEffect(() => {
        if (editingQueueIndex === null) return;

        const trigger = document.activeElement;
        document.querySelector<HTMLInputElement>(
            ".queues-edit-form input:not(:disabled)"
        )?.focus();

        return () => {
            if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus();
        };
    }, [editingQueueIndex]);

    // ===== Data Retrieval and Automatic Refresh =====

    // Retrieves saved Queues belonging to the authenticated Admin.
    async function loadQueues() {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        const response = await fetch(
            `${apiBaseUrl}/database/queue/get_queue_list`,
            {
                credentials: "include",
            }
        );

        if (!response.ok) {
            return;
        }

        const savedQueues = await response.json();

        // Maps backend field names to the local Queue structure.
        setQueues(
            savedQueues.map((queue: {
                queue_code: string;
                queue_name: string | null;
                prefix: string | null;
                description: string | null;
                service_id: number;
                service_name: string;
                active: boolean;
                pending_disable: boolean;
            }) => ({
                name: queue.queue_name ?? "",
                queueCode: queue.queue_code,
                prefix: queue.prefix ?? "",
                description: queue.description ?? "",
                serviceId: queue.service_id ?? null,
                serviceName: queue.service_name ?? "",
                active: queue.active,
                pendingDisable: queue.pending_disable,
                // Waiting statistics are currently initialized to zero.
                currentWait: 0,
                peopleWaiting: 0,
            }))
        );
    }

    // Retrieves Queues on page load and every five seconds to reflect status changes.
    useEffect(() => {
        void loadQueues();

        const interval = setInterval(() => {
            void loadQueues();
        }, 5000);

        return () => clearInterval(interval);
    }, []);

    // Retrieves live estimates whenever the Queue list is refreshed.
    useEffect(() => {
        const controller = new AbortController();

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        async function loadQueueEstimates() {
            const activeQueues = queues.filter(
                (queue) => queue.active && !queue.pendingDisable
            );

            const estimates = await Promise.all(
                activeQueues.map(async (queue) => {
                    try {
                        const response = await fetch(
                            `${apiBaseUrl}/database/customer/get_queue_estimate?queue_code=${encodeURIComponent(queue.queueCode)}`,
                            {
                                credentials: "include",
                                signal: controller.signal,
                            }
                        );

                        if (!response.ok) {
                            return [queue.queueCode, null] as const;
                        }

                        const data = await response.json();

                        return [
                            queue.queueCode,
                            data.estimated_wait_seconds ?? null
                        ] as const;

                    } catch {
                        return [queue.queueCode, null] as const;
                    }
                })
            );

            if (!controller.signal.aborted) {
                setQueueEstimates(Object.fromEntries(estimates));
            }
        }

        void loadQueueEstimates();

        return () => controller.abort();
    }, [queues]);

    // Calculates the average available estimate across a Service's active Queues.
    function getServiceWait(service: Service): string {
        if (!service.active) {
            return "Unavailable";
        }

        const estimates = queues
            .filter(
                (queue) =>
                    queue.serviceId === service.serviceId &&
                    queue.active &&
                    !queue.pendingDisable
            )
            .map((queue) => queueEstimates[queue.queueCode])
            .filter(
                (estimate): estimate is number =>
                    typeof estimate === "number" &&
                    Number.isFinite(estimate) &&
                    estimate >= 0
            );

        if (estimates.length === 0) {
            return "Unavailable";
        }

        const average =
            estimates.reduce((sum, estimate) => sum + estimate, 0) /
            estimates.length;

        return `${Math.ceil(average / 60)} min`;
    }

    // Retrieves saved Services when the page first opens.
    useEffect(() => {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        async function loadServices() {
            const response = await fetch(
                `${apiBaseUrl}/database/service/get_service_list`,
                {
                    credentials: "include",
                }
            );

            if (!response.ok) {
                return;
            }

            const savedServices = await response.json();

            // Maps saved Services to the local interface structure.
            setServices(
                savedServices.map((service: {
                    service_id: number;
                    service_name: string;
                    description: string | null;
                    active: boolean;
                    estimated_duration: number;
                }) => ({
                    serviceId: service.service_id,
                    name: service.service_name,
                    description: service.description ?? "",
                    active: service.active,
                    estimatedDuration: service.estimated_duration,
                    // Current Wait is currently a placeholder, not a live estimate.
                    currentWait: 0,
                }))
            );
        }

        void loadServices();
    }, []);


    // ===== Service Creation and Editing =====

    // Clears and closes the New Service form without creating a Service.
    function cancelNewService() {
        setNewServiceName("");
        setNewServiceDescription("");
        setShowNewService(false);
    }

    // Creates a Service in the database, then adds it to the page.
    async function createService() {
        if (!newServiceName.trim()) {
            alert("Enter a service name before creating the service.");
            return;
        }

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Creating service. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/service/add_service`,
            {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    service_name: newServiceName.trim(),
                    description: newServiceDescription.trim(),
                    active: true,
                    estimated_duration: 0,
                }),
            }
        );

        // Keep the form open if the backend rejects creation.
        if (!response.ok) {
            setStatusMessage("Could not create service.");
            console.error("Could not create service.");
            return;
        }

        const createdService = await response.json();

        // Add the saved Service to local state after backend confirmation.
        setServices([
            ...services,
            {
                serviceId: createdService.service_id,
                name: newServiceName.trim(),
                description: newServiceDescription.trim(),
                active: true,
                estimatedDuration: 0,
                currentWait: 0,
            },
        ]);

        setNewServiceName("");
        setNewServiceDescription("");
        setShowNewService(false);
        setStatusMessage("Service created.");
    }


    // Saves Service edits to the database and then updates the page.
    async function saveEdit() {
        if (editingIndex === null || !editName.trim()) {
            return;
        }

        const service = services[editingIndex];

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Saving service. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/service/update_service`,
            {
                method: "PUT",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    service_id: service.serviceId,
                    service_name: editName.trim(),
                    description: editDescription.trim(),
                    estimated_duration: editDuration,
                }),
            }
        );

        // Report rejected edits without updating the local Service list.
        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not update service.");
            console.error("Could not update service:", error);
            alert(`Could not update service: ${error}`);
            return;
        }

        const updatedServices = [...services];

        updatedServices[editingIndex] = {
            ...updatedServices[editingIndex],
            name: editName.trim(),
            description: editDescription.trim(),
            estimatedDuration: editDuration,
        };

        setServices(updatedServices);

        // Refreshes the Queue list after saving Service changes.
        await loadQueues();

        setEditingIndex(null);
        setEditName("");
        setEditDescription("");
        setStatusMessage("Service saved.");
    }

    // ===== Queue Creation and Editing =====

    // Clears and closes the New Queue form without creating a Queue.
    function cancelNewQueue() {
        setNewQueueName("");
        setNewQueuePrefix("");
        setNewQueueDescription("");
        setNewQueueServiceId(null);
        setNewQueueActive(true);
        setShowNewQueue(false);
    }


    // Creates a Queue in the database, then adds it to the page.
    async function createQueue() {
        if (!newQueueName.trim()) {
            alert("Enter a queue name before creating the queue.");
            return;
        }

        if (newQueueServiceId === null) {
            alert("Select a service before creating the queue.");
            return;
        }

        const selectedService = services.find(
            (service) => service.serviceId === newQueueServiceId
        );

        if (!selectedService) {
            alert("Selected service could not be found.");
            return;
        }

        // Prevent an active Queue from being created under a disabled Service.
        if (newQueueActive && !selectedService.active) {
            alert("An active queue cannot be created under a disabled service.");
            return;
        }

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Creating queue. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/queue/add_queue`,
            {
                method: "POST",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    queue_name: newQueueName.trim(),
                    prefix: newQueuePrefix.trim(),
                    description: newQueueDescription.trim(),

                    service_id: newQueueServiceId,



                    active: newQueueActive,
                }),
            }
        );

        // Preserve the form and display the backend error if creation fails.
        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not create queue.");
            console.error("Could not create queue:", error);
            alert(`Could not create queue: ${error}`);
            return;
        }

        const createdQueue = await response.json();

        // Add the newly created Queue using its assigned Queue code.
        setQueues([
            ...queues,
            {
                name: newQueueName.trim(),
                queueCode: createdQueue.queue_code,
                prefix: newQueuePrefix.trim(),
                description: newQueueDescription.trim(),
                serviceName: selectedService.name,
                serviceId: newQueueServiceId,
                active: newQueueActive,
                pendingDisable: false,
                currentWait: 0,
                peopleWaiting: 0,
            }
        ]);

        setNewQueueName("");
        setNewQueuePrefix("");
        setNewQueueDescription("");
        setNewQueueServiceId(null);
        setNewQueueActive(true);
        setShowNewQueue(false);
        setStatusMessage("Queue created.");
    }

    // Saves Queue edits to the database and exits edit mode on success.
    async function saveQueueEdit() {
        if (editingQueueIndex === null || !editQueueName.trim()) {
            return;
        }

        if (editQueueServiceId === null) {
            alert("Select a service before saving the queue.");
            return;
        }

        const selectedService = services.find(
            (service) => service.serviceId === editQueueServiceId
        );

        if (!selectedService) {
            alert("Selected service could not be found.");
            return;
        }

        const queue = queues[editingQueueIndex];

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Saving queue. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/queue/update_queue`,
            {
                method: "PUT",
                credentials: "include",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({
                    queue_code: queue.queueCode,
                    queue_name: editQueueName.trim(),
                    prefix: editQueuePrefix.trim(),
                    description: editQueueDescription.trim(),

                    service_id: editQueueServiceId,

                }),
            }
        );

        // Apply edits locally only after the backend accepts them.
        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not update queue.");
            console.error("Could not update queue:", error);
            alert(`Could not update queue: ${error}`);
            return;
        }

        const updatedQueues = [...queues];

        updatedQueues[editingQueueIndex] = {
            ...updatedQueues[editingQueueIndex],
            name: editQueueName.trim(),
            prefix: editQueuePrefix.trim(),
            description: editQueueDescription.trim(),
            serviceName: selectedService.name,
            serviceId: editQueueServiceId,
        };

        setQueues(updatedQueues);

        setEditingQueueIndex(null);
        setEditQueuePrefix("");
        setEditQueueDescription("");
        setEditQueueName("");
        setEditQueueServiceId(null);
        setStatusMessage("Queue saved.");
    }

    // Discards unsaved Queue changes and exits edit mode.
    function cancelQueueEdit() {
        setEditingQueueIndex(null);
        setEditQueueName("");
        setEditQueuePrefix("");
        setEditQueueDescription("");
        setEditQueueServiceId(null);
    }

    // ===== Queue Status and Deletion =====

    // Confirms deletion, requests removal, and refreshes the Queue list on success.
    async function deleteQueue(queue: Queue) {
        const confirmed = window.confirm(
            `Delete queue "${queue.name}"?`
        );

        if (!confirmed) {
            return;
        }

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Deleting queue. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/queue/delete_queue/${queue.queueCode}`,
            {
                method: "DELETE",
                credentials: "include",
            }
        );

        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not delete queue.");
            console.error("Could not delete queue:", error);
            alert("Could not delete queue.");
            return;
        }

        await loadQueues();
        setStatusMessage("Queue deleted.");
    }

    // Requests a Queue status change and reloads its resulting state.
    async function setQueueActive(queue: Queue, makeActive: boolean) {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Updating queue status. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/queue/set_active/${queue.queueCode}?make_active=${makeActive}`,
            {
                method: "PUT",
                credentials: "include",
            }
        );

        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not change queue status.");
            console.error("Could not change queue status:", error);
            alert("Could not change queue status.");
            return;
        }

        await loadQueues();
        setStatusMessage("Queue status updated.");
    }

    // ===== Service Status and Deletion =====

    // Changes the Service status and refreshes any affected Queues.
    async function setServiceActive(
        service: Service,
        makeActive: boolean
    ) {
        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Updating service status. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/service/set_active/${service.serviceId}?make_active=${makeActive}`,
            {
                method: "PUT",
                credentials: "include",
            }
        );

        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not change service status.");
            console.error("Could not change service status:", error);
            alert("Could not change service status.");
            return;
        }

        // Updates the Service status immediately on the page.
        setServices((currentServices) =>
            currentServices.map((currentService) =>
                currentService.serviceId === service.serviceId
                    ? {
                        ...currentService,
                        active: makeActive,
                    }
                    : currentService
            )
        );

        // Disabling a Service may also change its Queues.
        await loadQueues();
        setStatusMessage("Service status updated.");
    }

    // Confirms deletion and removes the Service from local state on success.
    async function deleteService(service: Service) {
        const confirmed = window.confirm(
            `Delete service "${service.name}"?`
        );

        if (!confirmed) {
            return;
        }

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        setStatusMessage("Deleting service. Please wait.");

        const response = await fetch(
            `${apiBaseUrl}/database/service/delete_service/${service.serviceId}`,
            {
                method: "DELETE",
                credentials: "include",
            }
        );

        if (!response.ok) {
            const error = await response.text();
            setStatusMessage("Could not delete service.");
            console.error("Could not delete service:", error);
            alert("Could not delete service.");
            return;
        }

        setServices((currentServices) =>
            currentServices.filter(
                (currentService) =>
                    currentService.serviceId !== service.serviceId
            )
        );
        setStatusMessage("Service deleted.");
    }


    // ===== Services & Queues Interface =====

    // Renders the Service and Queue management interface.
    return (
        // Main page container for the Services & Queues screen
        <div className="services-queues-page">
            {/* Reuses the shared website header */}
            <Header />

            {/* Contains the main content of this page */}
            <main className="services-queues-main">

                {/* Groups the main Services and Queues content together */}
                <section className="services-queues-content">
                    {/* Main title for this page */}
                    <h1 className="services-queues-title">Services & Queues</h1>
                    {/* Announces operation feedback to assistive technology. */}
                    <p className="screen-reader-only" role="status" aria-atomic="true">
                        {statusMessage}
                    </p>
                    {/* ===== Services Section ===== */}
                    <h2 className="services-and-queues-title">Services</h2>

                    {/* Opens the form used to create a new service */}
                    <button
                        className="services-button"
                        type="button"
                        onClick={() => {
                            setEditingIndex(null);
                            setShowNewService(true);
                        }}
                    >
                        + New Service
                    </button>

                    {/* ===== Create Service Form ===== */}
                    {/* Shows the New Service form only when showNewService is true */}
                    {showNewService && (
                        <div className="services-new-form">
                            <label htmlFor="service-name">Service Name</label>
                            {/* Stores the service name as the user types */}
                            <input
                                id="service-name"
                                type="text"
                                value={newServiceName}
                                onChange={(e) => setNewServiceName(e.target.value)}
                                placeholder="Enter service name"
                            />

                            {/* Stores a short description for the new service */}
                            <label htmlFor="service-description">Description</label>

                            <input
                                id="service-description"
                                type="text"
                                value={newServiceDescription}
                                onChange={(e) => setNewServiceDescription(e.target.value)}
                                placeholder="Enter service description"
                            />

                            {/* Keeps the Cancel and Create buttons together below the form */}
                            <div className="services-form-actions">
                                <button
                                    type="button"
                                    onClick={cancelNewService}
                                >
                                    Cancel
                                </button>

                                <button
                                    type="button"
                                    onClick={createService}
                                >
                                    Create
                                </button>
                            </div>

                        </div>
                    )}

                    {/* ===== Edit Service Form ===== */}
                    {/* Shows only when a service has been selected for editing */}

                    {editingIndex !== null && (
                        <div className="services-edit-form-top">
                            <h3>Edit Service</h3>

                            {/* Allows renaming only when the Service and all its Queues are fully disabled. */}
                            <label htmlFor="edit-service-name">Service Name</label>
                            <input
                                id="edit-service-name"
                                type="text"
                                value={editName}
                                onChange={(e) => setEditName(e.target.value)}
                                disabled={
                                    services[editingIndex].active ||
                                    queues.some(
                                        (queue) =>
                                            queue.serviceId === services[editingIndex].serviceId &&
                                            (queue.active || queue.pendingDisable)
                                    )
                                }
                            />

                            {/* Lets the service description be changed */}
                            <label htmlFor="edit-service-description">Description</label>
                            <input
                                id="edit-service-description"
                                type="text"
                                value={editDescription}
                                onChange={(e) => setEditDescription(e.target.value)}
                            />



                            {/* Shows which queues currently use this service */}
                            <div className="service-used-queues">
                                <p><strong>Used in Queues</strong></p>

                                {queues
                                    .filter((queue) =>
                                        queue.serviceId === services[editingIndex].serviceId
                                    )
                                    .map((queue, index) => (
                                        <p key={index}>{queue.name}</p>
                                    ))}
                            </div>

                            <div className="services-form-actions">
                                <button
                                    type="button"
                                    onClick={() => setEditingIndex(null)}
                                >
                                    Cancel
                                </button>

                                <button
                                    type="button"
                                    onClick={saveEdit}
                                >
                                    Save
                                </button>
                            </div>
                        </div>
                    )}

                    {/* ===== End Edit Service Form ===== */}

                    {/* ===== Service List ===== */}
                    {/* Displays all created services */}
                    <div className="services-list">
                        {/* Creates one row for each service stored in the services array */}
                        {services.map((service, index) => (
                            <div className="services-row" key={index}>
                                {/* Shows the saved service information */}
                                <div className="services-summary">
                                    <span>{service.name}</span>

                                    {/* Allows the Admin to activate or disable the Service. */}

                                    <select
                                        aria-label={`Status for service ${service.name}`}
                                        value={service.active ? "active" : "disabled"}
                                        onChange={(e) => {
                                            void setServiceActive(
                                                service,
                                                e.target.value === "active"
                                            );
                                        }}
                                    >
                                        <option value="active">Active</option>
                                        <option value="disabled">Disabled</option>
                                    </select>

                                    {/* Displays the average estimated wait across available Queues. */}
                                    <span>
                                        Avg. Estimated Wait: {getServiceWait(service)}
                                    </span>
                                </div>

                                {/* Loads this service's values into the Edit Service form above */}
                                <button
                                    type="button"
                                    aria-label={`Edit service ${service.name}`}
                                    onClick={() => {
                                        setShowNewService(false);
                                        setEditingIndex(index);
                                        setEditName(service.name);
                                        setEditDescription(service.description);
                                        setEditDuration(service.estimatedDuration);
                                    }}
                                >
                                    Edit
                                </button>

                                {/* Allows deletion only when the Service is disabled and has no Queues. */}

                                {!service.active &&
                                    !queues.some(
                                        (queue) => queue.serviceId === service.serviceId
                                    ) && (
                                        <button
                                            type="button"
                                            aria-label={`Delete service ${service.name}`}
                                            onClick={() => deleteService(service)}
                                        >
                                            Delete
                                        </button>
                                    )}

                            </div>
                        ))}
                    </div>


                    {/* ===== Queues Section ===== */}
                    <div className="queues-content">
                        {/* Marks the beginning of the Queue management area */}
                        <h2 className="services-and-queues-title">Queues</h2>

                        {/* Opens Create Queue mode and closes any queue currently being edited */}
                        <button
                            className="queues-button"
                            type="button"
                            onClick={() => {
                                if (services.length === 0) {
                                    alert("Create at least one service before creating a queue.");
                                    return;
                                }

                                setEditingQueueIndex(null);
                                setShowNewQueue(true);
                            }}
                        >
                            + New Queue
                        </button>

                        {/* ===== Create Queue Form ===== */}
                        {/* Shows the Create Queue form only when showNewQueue is true */}
                        {showNewQueue && (
                            // Collects all values needed to create a new queue
                            <div className="queues-new-form">
                                <h3>Create Queue</h3>
                                <label htmlFor="queue-name">Queue Name</label>

                                {/* Stores the queue name as the user types */}
                                <input
                                    id="queue-name"
                                    type="text"
                                    value={newQueueName}
                                    onChange={(e) => setNewQueueName(e.target.value)}
                                    placeholder="Enter queue name"
                                />

                                {/* Stores the short prefix used to identify this queue */}
                                <label htmlFor="queue-prefix">Prefix</label>
                                <input
                                    id="queue-prefix"
                                    type="text"
                                    value={newQueuePrefix}
                                    onChange={(e) => setNewQueuePrefix(e.target.value)}
                                    placeholder="Enter prefix"
                                />

                                {/* Stores a short description explaining the purpose of this queue */}
                                <label htmlFor="queue-description">Description</label>
                                <input
                                    id="queue-description"
                                    type="text"
                                    value={newQueueDescription}
                                    onChange={(e) => setNewQueueDescription(e.target.value)}
                                    placeholder="Enter description"
                                />

                                {/* Sets whether the new queue starts as active or disabled */}
                                <label htmlFor="queue-status">Status</label>
                                <select
                                    id="queue-status"
                                    value={newQueueActive ? "active" : "disabled"}
                                    onChange={(e) => setNewQueueActive(e.target.value === "active")}
                                >
                                    <option
                                        value="active"
                                        disabled={
                                            newQueueServiceId !== null &&
                                            !services.find(
                                                (service) => service.serviceId === newQueueServiceId
                                            )?.active
                                        }
                                    >
                                        Active
                                    </option>
                                    <option value="disabled">Disabled</option>
                                </select>

                                {/* Lists existing services so one can be assigned to this queue */}

                                <div className="queue-services-selection">
                                    <label htmlFor="queue-service">Service</label>

                                    <select
                                        id="queue-service"
                                        value={newQueueServiceId ?? ""}
                                        onChange={(e) => {
                                            const serviceId =
                                                e.target.value ? Number(e.target.value) : null;

                                            setNewQueueServiceId(serviceId);

                                            const selectedService = services.find(
                                                (service) => service.serviceId === serviceId
                                            );

                                            if (selectedService && !selectedService.active) {
                                                setNewQueueActive(false);
                                            }
                                        }}
                                    >
                                        <option value="">Select a service</option>

                                        {services.map((service) => (
                                            <option
                                                key={service.serviceId}
                                                value={service.serviceId}
                                            >
                                                {service.name}
                                                {!service.active ? " (Disabled)" : ""}
                                            </option>
                                        ))}
                                    </select>
                                </div>


                                <div className="queues-form-actions">
                                    {/* Clears the Create Queue form and closes it without saving a new queue */}
                                    <button
                                        type="button"
                                        onClick={cancelNewQueue}
                                    >
                                        Cancel
                                    </button>

                                    {/* Creates the queue using the current form values */}
                                    <button
                                        type="button"
                                        onClick={createQueue}
                                    >
                                        Create
                                    </button>
                                </div>
                            </div>
                        )}

                        {/* ===== Edit Queue Form ===== */}
                        {/* Shows the Edit Queue form only when a queue has been selected */}

                        {editingQueueIndex !== null && (

                            // Uses temporary edit values so changes are not saved until Save is pressed
                            <div className="queues-edit-form">
                                <h3>Edit Queue</h3>

                                {/* Allows renaming only when the Queue is fully disabled. */}
                                <label htmlFor="edit-queue-name">Queue Name</label>
                                <input
                                    id="edit-queue-name"
                                    type="text"
                                    value={editQueueName}
                                    onChange={(e) => setEditQueueName(e.target.value)}
                                    disabled={
                                        queues[editingQueueIndex].active ||
                                        queues[editingQueueIndex].pendingDisable
                                    }
                                />

                                {/* Allows changing the prefix only when the Queue is fully disabled. */}
                                <label htmlFor="edit-queue-prefix">Prefix</label>
                                <input
                                    id="edit-queue-prefix"
                                    type="text"
                                    value={editQueuePrefix}
                                    onChange={(e) => setEditQueuePrefix(e.target.value)}
                                    disabled={
                                        queues[editingQueueIndex].active ||
                                        queues[editingQueueIndex].pendingDisable
                                    }
                                />

                                {/* Lets the queue description be changed while editing */}
                                <label htmlFor="edit-queue-description">Description</label>
                                <input
                                    id="edit-queue-description"
                                    type="text"
                                    value={editQueueDescription}
                                    onChange={(e) => setEditQueueDescription(e.target.value)}
                                />



                                {/* Allows changing the assigned Service only when the Queue is fully disabled. */}

                                <div className="queue-services-selection">
                                    <label htmlFor="edit-queue-service">Service</label>

                                    <select
                                        id="edit-queue-service"
                                        value={editQueueServiceId ?? ""}
                                        onChange={(e) =>
                                            setEditQueueServiceId(
                                                e.target.value ? Number(e.target.value) : null
                                            )
                                        }
                                        disabled={
                                            queues[editingQueueIndex].active ||
                                            queues[editingQueueIndex].pendingDisable
                                        }
                                    >
                                        <option value="">Select a service</option>

                                        {services.map((service) => (
                                            <option
                                                key={service.serviceId}
                                                value={service.serviceId}
                                            >
                                                {service.name}
                                                {!service.active ? " (Disabled)" : ""}
                                            </option>
                                        ))}
                                    </select>
                                </div>

                                {/* ===== End Service assigned to queue ===== */}

                                <div className="queues-form-actions">
                                    {/* Discards the temporary edit values and closes Edit Queue mode */}
                                    <button type="button" onClick={cancelQueueEdit}>
                                        Cancel
                                    </button>
                                    {/* Saves the temporary edit values back into the selected queue */}
                                    <button type="button" onClick={saveQueueEdit}>
                                        Save
                                    </button>
                                </div>
                            </div>
                        )}

                        {/* ===== Queue List ===== */}
                        {/* Displays all queues that have been created */}
                        <div className="queues-list">
                            {/* Creates one row for each queue stored in the queues array */}
                            {queues.map((queue, index) => (
                                <div className="queues-row" key={index}>
                                    {/* Shows the saved queue name */}
                                    <span>{queue.name}</span>

                                    {/* Displays the Queue code and a QR link to its Service Information page. */}
                                    <span className="queue-code-display">
                                        <span className="queue-code-text">Code: {queue.queueCode}</span>
                                        {queue.queueCode && (
                                            <QRCodeCanvas
                                                value={`${window.location.origin}/service-information/${queue.queueCode}`}
                                                size={128}
                                            />
                                        )}
                                    </span>

                                    {/* Displays the Queue status, including Pending Disable while tickets are resolved. */}
                                    <select
                                        aria-label={`Status for queue ${queue.name} (${queue.queueCode})`}
                                        value={
                                            queue.pendingDisable
                                                ? "pending"
                                                : queue.active
                                                    ? "active"
                                                    : "disabled"
                                        }
                                        onChange={(e) => {
                                            if (e.target.value === "active") {
                                                void setQueueActive(queue, true);
                                            }

                                            if (e.target.value === "disabled") {
                                                void setQueueActive(queue, false);
                                            }
                                        }}
                                    >
                                        <option
                                            value="active"
                                            disabled={
                                                !services.find(
                                                    (service) => service.serviceId === queue.serviceId
                                                )?.active
                                            }
                                        >
                                            Active
                                        </option>

                                        {queue.pendingDisable && (
                                            <option value="pending" disabled>
                                                Pending Disable
                                            </option>
                                        )}

                                        <option value="disabled">Disabled</option>
                                    </select>

                                    {/* Loads this Queue's saved values into the Edit Queue form above. */}

                                    <button
                                        type="button"
                                        aria-label={`Edit queue ${queue.name} (${queue.queueCode})`}
                                        onClick={() => {
                                            setShowNewQueue(false);
                                            setEditingQueueIndex(index);
                                            setEditQueueName(queue.name);
                                            setEditQueuePrefix(queue.prefix);
                                            setEditQueueDescription(queue.description);
                                            setEditQueueServiceId(queue.serviceId);
                                        }}
                                    >
                                        Edit
                                    </button>

                                    {/* Allows deletion only when the Queue is fully disabled. */}
                                    {!queue.active && !queue.pendingDisable && (
                                        <button
                                            type="button"
                                            aria-label={`Delete queue ${queue.name} (${queue.queueCode})`}
                                            onClick={() => deleteQueue(queue)}
                                        >
                                            Delete
                                        </button>
                                    )}

                                </div>
                            ))}
                        </div> {/* End queues-list */}

                    </div> {/* End queues-content */}

                </section> {/* End services-queues-content */}

            </main> {/* End main page content */}

        </div> // End services-queues-page
    );
}

export default Services_Queues;