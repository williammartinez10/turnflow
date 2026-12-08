import "./CustomerQueueStatus.css";
import { useEffect, useState } from "react";
import { CheckCircle2, Clock3, Info, Ticket } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import Header from "../../../components/Header/Header";
import CustomerStatusAnnouncement from "./CustomerStatusAnnouncement";

/** Ticket information and Queue statistics returned by the backend. */
interface TicketStatus {
  ticket_number: number;
  queue_code: string;
  queue_name?: string | null;
  service?: string | null;
  organization_name?: string | null;
  status: string;
  position: number | null;
  people_ahead: number | null;
  now_serving: number[];
  estimated_wait_seconds?: number | null;
}

function formatEstimatedWait(seconds: number | null | undefined): string {
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds < 0) {
    return "Estimate unavailable";
  }

  if (seconds === 0) {
    return "Next in line";
  }

  if (seconds < 60) {
    return "Less than a minute";
  }

  const minutes = Math.ceil(seconds / 60);
  return minutes === 1 ? "About 1 minute" : `About ${minutes} minutes`;
}

/**
 * Displays ticket, queue, service, and status information.
 * Refreshes current Queue statistics every five seconds until service is completed.
 * Announces ticket status and position changes to screen readers.
 * Completed tickets display a confirmation and options to join or find a Queue ticket.
 */
function CustomerQueueStatus() {
  const location = useLocation();

  // Ticket and queue information passed from registration or ticket lookup.
  const ticketNumber = location.state?.ticketNumber || "";
  const queueCode = location.state?.queueCode || "";
  const serviceName = location.state?.serviceName;
  const organizationName = location.state?.organizationName;

  const [ticket, setTicket] = useState<TicketStatus | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");
  const [ticketMissing, setTicketMissing] = useState(false);
  const [returnToken, setReturnToken] = useState("");
  const [returningToQueue, setReturningToQueue] = useState(false);
  const [returnError, setReturnError] = useState("");

  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

  // Retrieve current ticket information and refresh it until service is completed.
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;

    setTicket(null);
    setTicketMissing(false);
    setError("");
    setIsLoading(false);

    if (!queueCode || !ticketNumber) {
      setError("Ticket information is missing. Please use Find My Ticket.");
      return;
    }

    const params = new URLSearchParams({
      queue_code: queueCode,
      ticket_number: String(ticketNumber),
    });

    // Listen for the Customer's completion notification.
    const events = typeof EventSource === "undefined"
      ? null
      : new EventSource(`${apiBaseUrl}/database/customer/ticket_events?${params}`);

    // Display the appropriate final ticket status.
    const handleFinalStatus = (status: "completed" | "no_show" | "canceled") => {
      if (controller.signal.aborted) {
        return;
      }

      // Stop automatic ticket retrieval.
      controller.abort();
      clearTimeout(timer);
      events?.close();

      // Display the existing final status screen.
      setTicket((previous) => ({
        ...previous,
        ticket_number: Number(ticketNumber),
        queue_code: queueCode,
        status: status,
        position: null,
        people_ahead: null,
        now_serving: [],
      }));

      setTicketMissing(false);
      setError("");
      setIsLoading(false);
    };

    // Listen for final ticket statuses.
    events?.addEventListener("completed", () => {
      handleFinalStatus("completed");
    });

    events?.addEventListener("no_show", () => {
      handleFinalStatus("no_show");
    });

    events?.addEventListener("canceled", () => {
      handleFinalStatus("canceled");
    });

    setIsLoading(true);

    const getTicket = async () => {
      let shouldRefresh = true;

      try {
        const response = await fetch(
          `${apiBaseUrl}/database/customer/get_ticket?${params}`,
          { signal: controller.signal }
        );

        if (response.status === 404) {
          if (!controller.signal.aborted) {
            setTicket(null);
            setTicketMissing(true);
            setError("");
            shouldRefresh = false;
            events?.close();
          }
          return;
        }

        if (!response.ok) {
          throw new Error("Could not retrieve ticket information.");
        }

        const retrievedTicket: TicketStatus = await response.json();

        if (!controller.signal.aborted) {
          setTicket(retrievedTicket);
          setError("");

          shouldRefresh =
            retrievedTicket.status !== "completed" &&
            retrievedTicket.status !== "no_show" &&
            retrievedTicket.status !== "canceled";

          if (!shouldRefresh) {
            events?.close();
          }
        }
      } catch {
        if (!controller.signal.aborted) {
          setError(
            "Could not update your ticket. Displayed information may be outdated. Retrying automatically."
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);

          if (shouldRefresh) {
            timer = setTimeout(getTicket, 5000);
          }
        }
      }
    };

    void getTicket();

    return () => {
      controller.abort();
      clearTimeout(timer);
      events?.close();
    };
  }, [apiBaseUrl, queueCode, ticketNumber]);

  // Use the retrieved status or the snapshot from registration or ticket lookup.
  const statuses: Record<string, { title: string; description: string }> = {
    waiting: {
      title: "Waiting",
      description: "You're currently waiting in the queue.",
    },
    called: {
      title: "It's Your Turn",
      description: "Please proceed to the service area.",
    },
    attending: {
      title: "Service in Progress",
      description: "You are currently receiving service.",
    },
    completed: {
      title: "Completed",
      description: "Your service has been completed.",
    },
    skipped: {
      title: "Ticket Skipped",
      description: "Your turn was temporarily postponed. Return to the Queue when you are ready to receive service.",
    },
    no_show: {
      title: "Ticket Canceled",
      description: "Your ticket was canceled because you did not arrive for your turn.",
    },
    canceled: {
      title: "Ticket Canceled",
      description: "Your ticket was canceled because the Queue was disabled.",
    },
  };

  const currentStatus = ticketMissing
    ? {
        title: "Ticket no longer available",
        description: "This ticket could not be found in the queue.",
      }
    : statuses[ticket?.status ?? location.state?.status] || {
        title: "Status Unavailable",
        description: "Look up your ticket again to retrieve its current status.",
      };

  // Show the completion view only after confirmation from the backend.
  const isCompleted = ticket?.status === "completed";
  const isCanceled =
    ticket?.status === "no_show" ||
    ticket?.status === "canceled";
  const isSkipped = ticket?.status === "skipped";
  const unavailable = isLoading ? "Loading..." : "Unavailable";


  const queueStatus = {
    organizationName:
      ticket?.organization_name || organizationName || "Organization unavailable",
    queueName: ticket?.queue_name || queueCode || "Queue unavailable",
    serviceName: ticket?.service || serviceName || "Service unavailable",
    position: !ticket
      ? unavailable
      : ticket.status === "called"
        ? "Called"
        : ticket.status === "waiting"
          ? ticket.position ?? "Unavailable"
          : "Not applicable",
    nowServing: !ticket
      ? unavailable
      : ticket.now_serving?.length
        ? ticket.now_serving.join(", ")
        : "Not serving yet",
    peopleAhead: !ticket
      ? unavailable
      : ticket.status === "called"
        ? 0
        : ticket.status === "waiting"
          ? ticket.people_ahead ?? "Unavailable"
          : "Not applicable",
    estimatedWait: !ticket
      ? unavailable
      : ticket.status === "called"
        ? "Your turn"
        : ticket.status === "attending"
          ? "In service"
          : ticket.status === "waiting"
            ? formatEstimatedWait(ticket.estimated_wait_seconds)
            : "Not applicable",
  };

  // Allows a skipped Customer to return to the Queue.
  async function returnToQueue() {
    if (!isSkipped || returningToQueue || !ticket) {
      return;
    }

    const token = returnToken.trim();

    if (token.length !== 43) {
      setReturnError("Please enter the valid return token received through SMS.");
      return;
    }

    setReturningToQueue(true);
    setReturnError("");

    try {
      const response = await fetch(
        `${apiBaseUrl}/database/customer/return_to_queue/${ticket.queue_code}/${ticket.ticket_number}`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            return_token: token,
          }),
        }
      );

      if (!response.ok) {
        const result = await response.json();

        setReturnError(
          typeof result.detail === "string"
            ? result.detail
            : "Could not return to the Queue."
        );
        return;
      }

      setReturnToken("");

    } catch {
      setReturnError("Unable to communicate with the server.");

    } finally {
      setReturningToQueue(false);
    }
  }


  return (
    <div className="customer-queue-status-page">
      <Header />

      <CustomerStatusAnnouncement
        ticketNumber={ticket?.ticket_number ?? ticketNumber}
        status={ticket?.status}
        title={currentStatus.title}
        description={currentStatus.description}
        position={ticket?.position}
        peopleAhead={ticket?.people_ahead}
      />

      <main className="customer-queue-status-main">
        <section className="customer-queue-status-content">
          <h1 className="customer-queue-status-title">
            Queue Status
          </h1>

          <div className="customer-queue-status-header">
            <h2>{queueStatus.queueName}</h2>

            <p className="customer-queue-status-organization">
              {queueStatus.organizationName}
            </p>

            <p className="customer-queue-status-service">
              Service: <span>{queueStatus.serviceName}</span>
            </p>
          </div>

          <div className="customer-queue-ticket">
            <Ticket
              className="customer-queue-ticket-icon"
              size={52}
              strokeWidth={1.8}
            />

            <div className="customer-queue-ticket-info">
              <span className="customer-queue-ticket-label">
                YOUR TICKET
              </span>

              <span className="customer-queue-ticket-number">
                {ticket?.ticket_number ?? (ticketNumber || "Unavailable")}
              </span>
            </div>
          </div>

          {!isCompleted && !ticketMissing && !isCanceled && (
            <div className="customer-queue-status-grid">
              <div className="customer-queue-status-item">
                <span className="customer-queue-status-label">
                  Your Position
                </span>

                <span className="customer-queue-status-value">
                  {queueStatus.position}
                </span>
              </div>

              <div className="customer-queue-status-item">
                <span className="customer-queue-status-label">
                  Now Serving
                </span>

                <span className="customer-queue-status-value">
                  {queueStatus.nowServing}
                </span>
              </div>

              <div className="customer-queue-status-item">
                <span className="customer-queue-status-label">
                  People Ahead
                </span>

                <span className="customer-queue-status-value">
                  {queueStatus.peopleAhead}
                </span>
              </div>

              <div className="customer-queue-status-item">
                <span className="customer-queue-status-label">
                  Estimated Wait
                </span>

                <span className="customer-queue-status-value">
                  {queueStatus.estimatedWait}
                </span>
              </div>
            </div>
          )}

          <div className="customer-queue-current-status">
            <div className="customer-queue-current-status-icon">
              {isCompleted ? (
                <CheckCircle2 size={24} strokeWidth={2} />
              ) : (
                <Clock3 size={24} strokeWidth={2} />
              )}
            </div>

            <div className="customer-queue-current-status-text">
              <h2>
                {isCompleted ? "Service completed" : currentStatus.title}
              </h2>

              <p>
                {isCompleted
                  ? `Your service for ticket ${ticket.ticket_number} has been completed.`
                  : currentStatus.description}
              </p>
            </div>
          </div>

          {(isCompleted || ticketMissing || isCanceled) && (
            <div className="customer-queue-completed-actions">
              <Link
                className="customer-queue-join-another"
                to="/join-queue"
              >
                Join a Queue
              </Link>

              <Link
                className="customer-queue-find-another"
                to="/find-ticket"
              >
                Find Another Ticket
              </Link>
            </div>
          )}

          {isSkipped && (
            <div className="customer-queue-return">
              <h3>Return to Queue</h3>

              <p>
                Enter the return token sent to your phone when
                you are ready to receive service.
              </p>

              <input
                type="text"
                placeholder="Enter return token"
                aria-label="Return token"
                value={returnToken}
                onChange={(event) => setReturnToken(event.target.value)}
                disabled={returningToQueue}
                autoComplete="off"
                spellCheck={false}
              />

              <button
                type="button"
                onClick={returnToQueue}
                disabled={
                  returningToQueue ||
                  returnToken.trim().length !== 43
                }
              >
                {returningToQueue
                  ? "Returning..."
                  : "Return to Queue"}
              </button>

              {returnError && (
                <p role="alert">{returnError}</p>
              )}
            </div>
          )}

          {error && (
            <p role="alert">
              {error}
            </p>
          )}

          {!isCompleted && !ticketMissing && !isCanceled && (
            <div className="customer-queue-update-info">
              <Info size={18} strokeWidth={2} />

              <p>
                Queue status refreshes automatically every 5 seconds.
              </p>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default CustomerQueueStatus;