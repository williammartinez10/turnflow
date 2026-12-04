import "./QueueConsole.css";
import Header from "../../components/Header/Header";
import { useParams } from "react-router-dom";
import { useEffect, useRef, useState } from "react";

type AssignedQueue = {
    queue_id: number;
    queue_name: string;
    queue_code: string;
    active: boolean;
    waiting_count: number;
    next_ticket: number | null;
};

type CurrentCustomer = {
    customer_id: number;
    ticket_id: number;
    phone_number: string;
    status: string;
    called_time: string | null;
};

function QueueConsole() {
    const { queueId } = useParams();

    const [queue, setQueue] = useState<AssignedQueue | null>(null);
    const [currentCustomer, setCurrentCustomer] =
        useState<CurrentCustomer | null>(null);

    // Stores the estimated waiting time for a new Customer in seconds.
    // Null indicates that an estimate is unavailable.
    const [estimatedWait, setEstimatedWait] =
        useState<number | null>(null);

    const [currentCustomerLoading, setCurrentCustomerLoading] =
        useState(true);

    const [currentCustomerError, setCurrentCustomerError] =
        useState(false);

    const actionsDialog = useRef<HTMLDialogElement>(null);

    const [callingNext, setCallingNext] = useState(false);
    const [startingService, setStartingService] = useState(false);
    const [completingCustomer, setCompletingCustomer] = useState(false);
    const [markingNoShow, setMarkingNoShow] = useState(false);
    const [skippingCustomer, setSkippingCustomer] = useState(false);
    const [refreshKey, setRefreshKey] = useState(0);

    useEffect(() => {
      if (
          callingNext ||
          startingService ||
          completingCustomer ||
          markingNoShow ||
          skippingCustomer
      ) {
          return;
      }

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        const controller = new AbortController();
        let timeout: ReturnType<typeof setTimeout>;

        setCurrentCustomerLoading(true);

        async function loadQueue() {
            try {
                const response = await fetch(
                    `${apiBaseUrl}/database/staff/get_my_assigned_queues`,
                    {
                        credentials: "include",
                        signal: controller.signal,
                    }
                );

                if (!response.ok) {
                    throw new Error("Could not load assigned queues.");
                }

                const queues: AssignedQueue[] = await response.json();

                const selectedQueue = queues.find(
                    (item) => item.queue_id === Number(queueId)
                );

                if (!selectedQueue) {
                    throw new Error("Queue is not assigned to Staff.");
                }

                const customerResponse = await fetch(
                    `${apiBaseUrl}/database/customer/get_current_customer/${selectedQueue.queue_code}`,
                    {
                        credentials: "include",
                        signal: controller.signal,
                    }
                );

                if (!customerResponse.ok) {
                    throw new Error("Could not load Current Customer.");
                }

                const customer: CurrentCustomer | null =
                    await customerResponse.json();

                // Retrieve the estimated wait independently of existing tickets.
                let estimatedWaitSeconds: number | null = null;

                try {
                    const estimateResponse = await fetch(
                        `${apiBaseUrl}/database/customer/get_queue_estimate?queue_code=${encodeURIComponent(selectedQueue.queue_code)}`,
                        {
                            credentials: "include",
                            signal: controller.signal,
                        }
                    );

                    if (estimateResponse.ok) {
                        const estimate = await estimateResponse.json();

                        estimatedWaitSeconds =
                            estimate.estimated_wait_seconds ?? null;
                    }
                } catch (error) {
                    console.error("Could not retrieve estimated wait.", error);
                }

                if (!controller.signal.aborted) {
                    setQueue(selectedQueue);
                    setCurrentCustomer(customer);
                    setCurrentCustomerError(false);
                    setEstimatedWait(estimatedWaitSeconds);
                }

            } catch (error) {
                if (!controller.signal.aborted) {
                    console.error(error);
                    setQueue(null);
                    setCurrentCustomer(null);
                    setCurrentCustomerError(true);
                    setEstimatedWait(null);
                }

            } finally {
                if (!controller.signal.aborted) {
                    setCurrentCustomerLoading(false);

                    timeout = setTimeout(() => {
                        void loadQueue();
                    }, 5000);
                }
            }
        }

        void loadQueue();

        return () => {
            controller.abort();
            clearTimeout(timeout);
        };

    }, [
        queueId,
        refreshKey,
        callingNext,
        startingService,
        completingCustomer,
        markingNoShow,
        skippingCustomer
    ]);

  // Determines whether the Staff can call another Customer.
  const canCallNext =
      queue !== null &&
      queue.queue_id === Number(queueId) &&
      queue.active &&
      queue.waiting_count > 0 &&
      currentCustomer === null &&
      !currentCustomerLoading &&
      !currentCustomerError &&
      !callingNext &&
      !startingService &&
      !completingCustomer &&
      !markingNoShow &&
      !skippingCustomer;

  // Determines whether the Staff can start the service.
  const canStartService =
      queue !== null &&
      queue.queue_id === Number(queueId) &&
      currentCustomer !== null &&
      currentCustomer.status === "called" &&
      !currentCustomerLoading &&
      !currentCustomerError &&
      !callingNext &&
      !startingService &&
      !completingCustomer &&
      !markingNoShow &&
      !skippingCustomer;

  // Determines whether the Staff can complete the current Customer.
  const canCompleteCustomer =
      queue !== null &&
      queue.queue_id === Number(queueId) &&
      currentCustomer !== null &&
      currentCustomer.status === "attending" &&
      !currentCustomerLoading &&
      !currentCustomerError &&
      !callingNext &&
      !startingService &&
      !completingCustomer &&
      !markingNoShow &&
      !skippingCustomer;

  // Determines whether the Staff can mark a Customer as No Show.
  const canMarkNoShow =
      queue !== null &&
      queue.queue_id === Number(queueId) &&
      currentCustomer !== null &&
      currentCustomer.status === "called" &&
      !currentCustomerLoading &&
      !currentCustomerError &&
      !callingNext &&
      !startingService &&
      !completingCustomer &&
      !markingNoShow &&
      !skippingCustomer;

  // Determines whether the Staff can skip the called Customer.
  const canSkipCustomer =
      queue !== null &&
      queue.queue_id === Number(queueId) &&
      queue.active &&
      currentCustomer !== null &&
      currentCustomer.status === "called" &&
      !currentCustomerLoading &&
      !currentCustomerError &&
      !callingNext &&
      !startingService &&
      !completingCustomer &&
      !markingNoShow &&
      !skippingCustomer;

    // Calls the next waiting Customer in the Queue.
    async function callNextCustomer() {
        if (!canCallNext || !queue) {
            return;
        }

        setCallingNext(true);

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        try {
            const response = await fetch(
                `${apiBaseUrl}/database/customer/pop_customer_from_${queue.queue_code}`,
                {
                    method: "DELETE",
                    credentials: "include",
                }
            );

            if (!response.ok) {
                const error = await response.text();
                alert(`Could not call next customer: ${error}`);
                return;
            }
        } catch {
            alert("Unable to communicate with the server.");
        } finally {
            setCurrentCustomerLoading(true);
            setRefreshKey((previous) => previous + 1);
            setCallingNext(false);
        }
    }

    // Starts service for the Customer assigned to the Staff.
    async function startService() {
        if (!canStartService || !queue || !currentCustomer) {
            return;
        }

        setStartingService(true);

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        try {
            const response = await fetch(
                `${apiBaseUrl}/database/customer/start_service/${queue.queue_code}/${currentCustomer.ticket_id}`,
                {
                    method: "PUT",
                    credentials: "include",
                }
            );

            if (!response.ok) {
                const error = await response.text();
                alert(`Could not start service: ${error}`);
                return;
            }

        } catch {
            alert("Unable to communicate with the server.");

        } finally {
            setCurrentCustomerLoading(true);
            setRefreshKey((previous) => previous + 1);
            setStartingService(false);
        }
    }

    // Completes the Customer currently being served by the Staff.
    async function completeCustomer() {
        if (!canCompleteCustomer || !queue || !currentCustomer) {
            return;
        }

        setCompletingCustomer(true);

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        try {
            const response = await fetch(
                `${apiBaseUrl}/database/customer/complete_customer/${queue.queue_code}/${currentCustomer.ticket_id}`,
                {
                    method: "PUT",
                    credentials: "include",
                }
            );

            if (!response.ok) {
                const error = await response.text();
                alert(`Could not complete customer: ${error}`);
                return;
            }

        } catch {
            alert("Unable to communicate with the server.");

        } finally {
            setCurrentCustomerLoading(true);
            setRefreshKey((previous) => previous + 1);
            setCompletingCustomer(false);
        }
    }

    // Cancels the ticket of a Customer who did not arrive.
    async function markNoShow() {
        if (!canMarkNoShow || !queue || !currentCustomer) {
            return;
        }

        setMarkingNoShow(true);

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        try {
            const response = await fetch(
                `${apiBaseUrl}/database/customer/no_show/${queue.queue_code}/${currentCustomer.ticket_id}`,
                {
                    method: "PUT",
                    credentials: "include",
                }
            );

            if (!response.ok) {
                const error = await response.text();
                alert(`Could not mark customer as No Show: ${error}`);
                return;
            }

        } catch {
            alert("Unable to communicate with the server.");

        } finally {
            setCurrentCustomerLoading(true);
            setRefreshKey((previous) => previous + 1);
            setMarkingNoShow(false);
        }
    }

    // Temporarily postpones the called Customer.
    async function skipCustomer() {
        if (!canSkipCustomer || !queue || !currentCustomer) {
            return;
        }

        setSkippingCustomer(true);

        const apiBaseUrl =
            import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

        try {
            const response = await fetch(
                `${apiBaseUrl}/database/customer/skip_customer/${queue.queue_code}/${currentCustomer.ticket_id}`,
                {
                    method: "PUT",
                    credentials: "include",
                }
            );

            if (!response.ok) {
                const error = await response.text();
                alert(`Could not skip customer: ${error}`);
                return;
            }

        } catch {
            alert("Unable to communicate with the server.");

        } finally {
            setCurrentCustomerLoading(true);
            setRefreshKey((previous) => previous + 1);
            setSkippingCustomer(false);
        }
    }

    return (
        <div className="queue-console-page">
            <Header />

            <main className="queue-console-main">
                <section className="queue-console-content">

                    <h1>Queue Console</h1>

                    <p className="queue-console-name">
                        {queue?.queue_name ?? "Loading Queue..."}
                    </p>

                    <div className="queue-console-grid">

                        <div className="queue-console-stat">
                            <span>Now Serving</span>
                            <strong>
                                {!currentCustomerLoading &&
                                !currentCustomerError &&
                                currentCustomer
                                    ? `#${currentCustomer.ticket_id}`
                                    : "—"}
                            </strong>
                        </div>

                        <div className="queue-console-stat">
                            <span>People Waiting</span>
                            <strong>{queue?.waiting_count ?? 0}</strong>
                        </div>

                        <div className="queue-console-stat">
                            <span>Next in Line</span>
                            <strong>
                                {queue?.next_ticket != null
                                    ? `#${queue.next_ticket}`
                                    : "—"}
                            </strong>
                        </div>

                        <div className="queue-console-stat">
                            <span>Estimated Wait</span>
                            <strong>
                                {estimatedWait === null
                                    ? "—"
                                    : `${Math.ceil(estimatedWait / 60)} min`}
                            </strong>
                        </div>

                    </div>

                    <section className="queue-console-current">
                        <strong>Current Customer</strong>

                        {currentCustomerLoading ? (
                            <p>Loading Current Customer...</p>
                        ) : currentCustomerError ? (
                            <p>Unable to load Current Customer.</p>
                        ) : currentCustomer ? (
                            <>
                                <p>Ticket: #{currentCustomer.ticket_id}</p>
                                <p>Phone: {currentCustomer.phone_number}</p>
                            </>
                        ) : (
                            <p>No Customer is currently being served.</p>
                        )}

                        <button
                            type="button"
                            onClick={() => actionsDialog.current?.showModal()}
                        >
                            Open Actions
                        </button>
                    </section>
                    <dialog
                        ref={actionsDialog}
                        className="queue-actions-dialog"
                        aria-labelledby="queue-actions-title"
                    >
                        <h2 id="queue-actions-title">Ticket Actions</h2>

                        <div className="queue-actions-ticket">
                            <span>Current Ticket</span>

                            <strong>
                                {currentCustomer
                                    ? `#${currentCustomer.ticket_id}`
                                    : "—"}
                            </strong>

                            <p>
                                {currentCustomerLoading
                                    ? "Loading Current Customer..."
                                    : currentCustomerError
                                        ? "Unable to load Current Customer."
                                        : currentCustomer?.status === "called"
                                            ? "Waiting for Customer to arrive"
                                            : currentCustomer?.status === "attending"
                                                ? "Service in progress"
                                                : "No active customer"}
                            </p>
                        </div>

                        <div className="queue-actions-buttons">

                            <button
                                type="button"
                                onClick={callNextCustomer}
                                disabled={!canCallNext}
                            >
                                {callingNext ? "Calling..." : "Call Next"}
                            </button>

                            <button
                                type="button"
                                onClick={startService}
                                disabled={!canStartService}
                            >
                                {startingService
                                    ? "Starting..."
                                    : "Start Service"}
                            </button>

                            <button
                                type="button"
                                onClick={completeCustomer}
                                disabled={!canCompleteCustomer}
                            >
                                {completingCustomer
                                    ? "Completing..."
                                    : "Complete Service"}
                            </button>

                            <div className="queue-actions-secondary">
                                <button
                                    type="button"
                                    onClick={skipCustomer}
                                    disabled={!canSkipCustomer}
                                >
                                    {skippingCustomer
                                        ? "Skipping..."
                                        : "Skip Ticket"}
                                </button>

                                <button
                                    type="button"
                                    onClick={markNoShow}
                                    disabled={!canMarkNoShow}
                                >
                                    {markingNoShow
                                        ? "Canceling..."
                                        : "No Show"}
                                </button>
                            </div>

                        </div>

                        <button
                            type="button"
                            className="queue-actions-close"
                            onClick={() => actionsDialog.current?.close()}
                        >
                            Close Actions
                        </button>
                    </dialog>
                </section>
            </main>
        </div>
    );
}

export default QueueConsole;