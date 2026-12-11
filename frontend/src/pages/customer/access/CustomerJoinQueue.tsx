import "./CustomerJoinQueue.css";
import { ScanQrCode } from "lucide-react";
import QrScanner from "qr-scanner";
import { Link, useNavigate } from "react-router-dom";
import { useEffect, useRef, useState } from "react";
import type { SyntheticEvent } from "react";
import Header from "../../../components/Header/Header";

/** Queue fields returned by the backend and passed through the joining flow. */
interface Queue {
  queue_id: number;
  // New changes
  service_id: number;
  service_name: string;
  queue_code: string;
  organization_name?: string | null;
}

// Dummy queues for testing without the backend.
// const mockQueues: Queue[] = [
//   {
//     queue_id: 1,
//     service_ids: [1],
//     service_names: ["Medicine"],
//     queue_code: "ABC-123-45",
//   },
//   {
//     queue_id: 2,
//     service_ids: [2],
//     service_names: ["Lawyer"],
//     queue_code: "DEF-678-90",
//   },
// ];

/**
 * Lets a customer find a queue by entering a code or scanning a QR code
 * and review its service before joining. Also provides access to ticket lookup.
 */
function CustomerJoinQueue() {
  const navigate = useNavigate();
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

  const [queueCode, setQueueCode] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const qrDialog = useRef<HTMLDialogElement>(null);
  const qrVideo = useRef<HTMLVideoElement>(null);
  const qrScanner = useRef<QrScanner | null>(null);

  useEffect(() => {
    return () => {
      qrScanner.current?.destroy();
      qrScanner.current = null;
    };
  }, []);

  const handleFindQueue = (e: SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault();
    void findQueue(queueCode);
  };

  /** Looks up an active queue using a typed or scanned code. */
  const findQueue = async (code: string) => {
    setError("");
    setIsLoading(true);

    let selectedQueue: Queue | null = null;

    try {
      const response = await fetch(
        `${apiBaseUrl}/database/queue/get_active_withcode/${encodeURIComponent(code.trim())}`,
        {
          method: "GET",
        }
      );

      if (!response.ok) {
        setError("Queue not found or currently disabled.");
        setIsLoading(false);
        return;
      }

      selectedQueue = await response.json();
    } catch (error) {
      console.warn("Could not connect to backend.", error);
      setError("Could not connect to the server.");
      setIsLoading(false);
      return;
    }

    if (selectedQueue) {
      navigate("/service-information", {
        state: {
          queueCode: selectedQueue.queue_code,
          serviceId: selectedQueue.service_id,
          serviceName: selectedQueue.service_name,
          queueId: selectedQueue.queue_id,
          organizationName: selectedQueue.organization_name,
        },
      });
    } else {
      setError("Queue not found. Please check the code and try again.");
    }

    setIsLoading(false);
  };

  const closeQrScanner = () => {
    qrScanner.current?.destroy();
    qrScanner.current = null;
    qrDialog.current?.close();
  };

  const handleQrCode = async () => {
    const dialog = qrDialog.current;
    const video = qrVideo.current;

    if (!dialog || !video || dialog.open || isLoading) return;

    setError("");
    dialog.showModal();

    const scanner = new QrScanner(
      video,
      ({ data }) => {
        const code = data.trim();
        if (qrScanner.current !== scanner || !code) return;

        closeQrScanner();
        setQueueCode(code);
        void findQueue(code);
      },
      { preferredCamera: "environment" }
    );

    qrScanner.current = scanner;

    try {
      await scanner.start();
    } catch {
      if (qrScanner.current !== scanner) return;

      closeQrScanner();
      setError("Could not open the camera. Enter the queue code manually.");
    }
  };

  return (
    <div className="customer-join-queue-page">
      <Header />

      <main className="customer-join-queue-main">
        <section className="customer-join-queue-content">
          <h1 className="customer-join-queue-title">
            Join a Queue
          </h1>

          <form
            className="customer-join-queue-form"
            onSubmit={handleFindQueue}
          >
            <div className="queue-code-group">
              <label
                className="queue-code-label"
                htmlFor="queue-code"
              >
                Queue / Service Code
              </label>

              <input
                className="queue-code-input"
                id="queue-code"
                name="queue-code"
                type="text"
                placeholder="XXX-XXX-XX"
                value={queueCode}
                onChange={(e) => setQueueCode(e.target.value)}
                aria-describedby="queue-code-help"
                required
              />
            </div>

            <p className="queue-code-help" id="queue-code-help">
              Enter the code provided by the organization, including any hyphens.
            </p>

            {error && (
              <p
                role="alert"
                style={{ color: "#ff0000", textAlign: "center" }}
              >
                {error}
              </p>
            )}

            <p className="screen-reader-only" role="status" aria-atomic="true">
              {isLoading ? "Finding your queue. Please wait." : ""}
            </p>

            <button
              className="find-queue-button"
              type="submit"
              disabled={isLoading}
            >
              {isLoading ? "Finding Queue..." : "Find Queue"}
            </button>
          </form>

          <div className="qr-section">
            <p className="qr-section-label">
              Optional shortcut
            </p>

            <button
              className="qr-button"
              type="button"
              onClick={handleQrCode}
              aria-label="Use QR Code"
            >
              <ScanQrCode size={48} strokeWidth={1.6} />
            </button>

            <p className="qr-button-label">
              Use QR Code
            </p>
          </div>

          <dialog
            ref={qrDialog}
            className="qr-scanner-dialog"
            aria-label="Scan a queue QR code"
            onCancel={(event) => {
              event.preventDefault();
              closeQrScanner();
            }}
          >
            <p>Point your camera at the QR code for your service.</p>
            <video
              ref={qrVideo}
              className="qr-scanner-preview"
              playsInline
              muted
            />
            <button type="button" onClick={closeQrScanner}>
              Cancel
            </button>
          </dialog>

          <section className="existing-ticket-section">
            <h2>Already have a ticket?</h2>

            <p>
              Look up your status with your ticket number — no login needed.
            </p>

            <Link
              className="find-ticket-button"
              to="/find-ticket"
            >
              Find My Ticket
            </Link>
          </section>
        </section>
      </main>
    </div>
  );
}

export default CustomerJoinQueue;