import json
import os
import random
import threading
import time
import requests

DEFAULT_URL = "http://127.0.0"
CRASH_LOG_FILE = "crash_reports.jsonl"


class CoverageGuidedCorpus:
    """Thread-safe shared corpus that stores interesting (phone, queue) seeds and metrics."""

    def __init__(self, initial_phone: str, initial_queue: str):
        self.lock = threading.Lock()
        self.corpus: list[tuple[str, str]] = [(initial_phone, initial_queue)]
        self.seen_behaviors: set[tuple[int, str]] = set()
        self.seen_hashes: set[tuple[str, str]] = set()
        self.status_counts: dict[int, int] = {}
        self.crashes: list[dict] = []

    def pick_seed(self, rng: random.Random) -> tuple[str, str]:
        with self.lock:
            return rng.choice(self.corpus)

    def record_result(
        self,
        phone: str,
        queue: str,
        status_code: int,
        response_snippet: str,
    ) -> bool:
        is_new_coverage = False
        signature = (status_code, response_snippet[:80])

        with self.lock:
            self.seen_hashes.add((phone, queue))
            self.status_counts[status_code] = self.status_counts.get(status_code, 0) + 1

            if signature not in self.seen_behaviors:
                self.seen_behaviors.add(signature)
                self.corpus.append((phone, queue))
                is_new_coverage = True

            if status_code >= 500:
                crash_entry = {
                    "status_code": status_code,
                    "payload": {"phone_number": phone, "queue_code": queue},
                    "response": response_snippet,
                }
                self.crashes.append(crash_entry)
                with open(CRASH_LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(json.dumps(crash_entry) + "\n")

        return is_new_coverage


def mutate_field(rng: random.Random, seed: str, enabled: bool) -> str:
    if not enabled:
        return seed

    mode = rng.randint(0, 4)
    out = seed

    if mode == 0 and out:
        chars = list(out)
        for _ in range(rng.randint(1, 3)):
            chars[rng.randrange(len(chars))] = chr(rng.randint(0, 255))
        out = "".join(chars)
    elif mode == 1:
        tokens = ["'", "\"", ";", "--", "\x00", "\n", "\r", "787-", "ABC-", "' OR '1'='1"]
        tok = rng.choice(tokens)
        pos = rng.randint(0, len(out))
        out = out[:pos] + tok + out[pos:]
    elif mode == 2:
        extra = rng.randint(16, 128)
        suffix = "".join(chr(rng.randint(32, 126)) for _ in range(extra))
        out += suffix
    elif mode == 3:
        out = out[: rng.randrange(len(out))] if out else ""
    else:
        out = f"{rng.randint(100,999)}-{rng.randint(100,999)}-{rng.randint(1000,9999)}"

    return out


def thread_worker(
    thread_id: int,
    num_requests: int,
    corpus: CoverageGuidedCorpus,
    start_barrier: threading.Barrier,
    fuzz_phone: bool,
    fuzz_queue: bool,
    fixed_phone: str,
    fixed_queue: str,
    url: str,
    dry_run: bool,
):
    rng = random.Random(thread_id * 100003 + int(time.time()))
    session = requests.Session()

    start_barrier.wait()

    for _ in range(num_requests):
        seed_phone, seed_queue = corpus.pick_seed(rng)
        # Keep the locked field strictly equal to fixed_phone / fixed_queue
        phone_val = mutate_field(rng, seed_phone, True) if fuzz_phone else fixed_phone
        queue_val = mutate_field(rng, seed_queue, True) if fuzz_queue else fixed_queue

        payload = {
            "phone_number": phone_val,
            "queue_code": queue_val,
        }

        if dry_run:
            sim_status = 500 if ("\x00" in phone_val or "\x00" in queue_val) else (
                200 if len(phone_val) == 12 else 422
            )
            corpus.record_result(phone_val, queue_val, sim_status, f"Simulated {sim_status}")
            continue

        try:
            resp = session.post(url, json=payload, timeout=30)
            is_new = corpus.record_result(phone_val, queue_val, resp.status_code, resp.text)

            if resp.status_code >= 500:
                print(f"[!] [Thread {thread_id}] 500 CRASH on payload: {json.dumps(payload)}")
            elif is_new:
                print(f"[+] [Thread {thread_id}] New behavior ({resp.status_code}) added to corpus.")

        except requests.exceptions.RequestException as e:
            corpus.record_result(phone_val, queue_val, 0, str(e))
            print(f"[!] [Thread {thread_id}] Connection/Timeout Error: {e}")


def run_fuzz_stress_test(
    total_requests: int = 500,
    num_threads: int = 4,
    fuzz_phone: bool = True,
    fuzz_queue: bool = True,
    fixed_phone: str = "555-123-4567",
    fixed_queue: str = "ABC-123-45",
    url: str = DEFAULT_URL,
    dry_run: bool = True,
):
    """
    Runs a multi-threaded coverage-guided fuzzer and stress test.
    - total_requests: Exact number of requests to send across all threads.
    - fuzz_phone / fuzz_queue: Set False to lock that field to fixed_phone / fixed_queue.
    """
    if os.path.exists(CRASH_LOG_FILE):
        os.remove(CRASH_LOG_FILE)

    corpus = CoverageGuidedCorpus(fixed_phone, fixed_queue)

    # Distribute exact total_requests across threads (handles uneven divisions cleanly)
    base_reqs, remainder = divmod(total_requests, num_threads)
    thread_quotas = [base_reqs + (1 if tid < remainder else 0) for tid in range(num_threads)]

    start_barrier = threading.Barrier(num_threads + 1)
    threads: list[threading.Thread] = []

    mode_label = "DRY RUN (Simulated)" if dry_run else f"LIVE STRESS TEST -> {url}"
    print(f"=== Starting API Fuzzer & Stress Test [{mode_label}] ===")
    print(
        f"Threads: {num_threads} | Exact Requests: {total_requests} | "
        f"Phone: {'FUZZED' if fuzz_phone else f'FIXED ({fixed_phone})'} | "
        f"Queue: {'FUZZED' if fuzz_queue else f'FIXED ({fixed_queue})'}\n"
    )

    for tid in range(num_threads):
        t = threading.Thread(
            target=thread_worker,
            args=(
                tid,
                thread_quotas[tid],
                corpus,
                start_barrier,
                fuzz_phone,
                fuzz_queue,
                fixed_phone,
                fixed_queue,
                url,
                dry_run,
            ),
            name=f"FuzzWorker-{tid}",
        )
        threads.append(t)
        t.start()

    start_barrier.wait()
    t_start = time.perf_counter()

    for t in threads:
        t.join()

    elapsed_sec = time.perf_counter() - t_start
    unique_count = len(corpus.seen_hashes)
    dup_rate = 100.0 * (1.0 - (unique_count / max(1, total_requests)))
    rps = total_requests / max(1e-9, elapsed_sec)

    print("\n" + "=" * 72)
    print("=== Fuzzing & Stress Test Summary ===")
    print(f"Total Requests Sent : {total_requests:,}")
    print(f"Elapsed Wall Time   : {elapsed_sec:.4f} s")
    print(f"Throughput          : {rps:,.1f} req/s")
    print(f"Duplicate Rate      : {dup_rate:.2f}% ({total_requests - unique_count:,} duplicates)")
    print(f"Corpus Size Grown   : {len(corpus.corpus)} interesting seeds discovered")
    print(f"Status Breakdown    : {dict(sorted(corpus.status_counts.items()))}")
    print(f"500 Crashes Found   : {len(corpus.crashes)} (Saved to {CRASH_LOG_FILE})")
    print("=" * 72 + "\n")


if __name__ == "__main__":
    # Example 1: Run 100 times, fuzz phone_number only, lock queue_code to "XYZ-999-88"
    run_fuzz_stress_test(
        total_requests=100,
        num_threads=4,
        fuzz_phone=True,
        fuzz_queue=False,
        fixed_queue="XYZ-999-88",
        dry_run=True,
    )

    # Example 2: Run 100 times, fuzz queue_code only, lock phone_number to "787-555-0199"
    run_fuzz_stress_test(
        total_requests=100,
        num_threads=4,
        fuzz_phone=False,
        fuzz_queue=True,
        fixed_phone="787-555-0199",
        dry_run=True,
    )

    # Example 3: Run 250 times, fuzz BOTH simultaneously
    run_fuzz_stress_test(
        total_requests=250,
        num_threads=4,
        fuzz_phone=True,
        fuzz_queue=True,
        dry_run=True,
    )