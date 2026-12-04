import random
import string
# import requests  # Uncomment when running against your live REST API

def run_fuzzer(
    queue_code: str = None,
    iterations: int = 40,
    corrupt_percentage: float = 33.0,
    num_fuzzed: int = None,
    url: str = "http://127.0.0"
):
    """
    Runs a sequential mutation-based fuzzer.
    
    Args:
        queue_code: Specific queue code to use. If None or empty, generates and mutates a default code.
        iterations: Total number of inputs to generate and send (default: 40).
        corrupt_percentage: Percentage (0 to 100) of inputs to corrupt when `num_fuzzed` is None (default: 33.0).
        num_fuzzed: Optional exact count of corrupted inputs. Overrides `corrupt_percentage` if provided.
        url: Target REST API endpoint.
    """
    use_fixed_queue = bool(queue_code and queue_code.strip())
    
    # Clamp percentage between 0 and 100 and convert to a 0.0 - 1.0 probability
    clamped_pct = max(0.0, min(100.0, float(corrupt_percentage)))
    corrupt_prob = clamped_pct / 100.0

    # Pre-select exact indices to corrupt if `num_fuzzed` is explicitly specified
    if num_fuzzed is not None:
        clamped_fuzzed = max(0, min(num_fuzzed, iterations))
        fuzzed_indices = set(random.sample(range(iterations), clamped_fuzzed))
    else:
        fuzzed_indices = None

    def generate_fuzzed_customer(base_num: int, force_corrupt: bool):
        valid_phone = f"{base_num}-{base_num}-{base_num}2"
        active_queue = queue_code if use_fixed_queue else f"NUU-{random.randint(100, 999)}-{random.randint(10, 99)}"
        
        payload = {
            "phone_number": valid_phone,
            "queue_code": active_queue,
        }

        if force_corrupt:
            mutation_type = random.choice([
                "wrong_types",
                "mangled_structure",
                "boundary_values",
                "missing_keys",
                "extra_keys"
            ])
            tag = f"[CORRUPTED: {mutation_type}]"

            if mutation_type == "wrong_types":
                payload["phone_number"] = random.choice([base_num, None, True, ["123", "456"]])
                if not use_fixed_queue:
                    payload["queue_code"] = random.choice([99999, False, {"nested": "bad"}])

            elif mutation_type == "mangled_structure":
                mangled_payload = random.choice([
                    [valid_phone, active_queue],
                    f"{valid_phone}:{active_queue}",
                    {"data": {"customer": payload}},
                    None
                ])
                return mangled_payload, tag

            elif mutation_type == "boundary_values":
                garbage = "".join(random.choices(string.printable, k=50))
                payload["phone_number"] = random.choice(["", "000-000-0000", "\x00\xff\xfe", garbage])
                if not use_fixed_queue:
                    payload["queue_code"] = random.choice(["", "A" * 50, "'; DROP TABLE customers;--"])

            elif mutation_type == "missing_keys":
                if use_fixed_queue:
                    del payload["phone_number"]
                else:
                    key_to_remove = random.choice(["phone_number", "queue_code", "both"])
                    if key_to_remove == "both":
                        return {}, tag
                    del payload[key_to_remove]

            elif mutation_type == "extra_keys":
                payload["unexpected_field"] = random.randint(-99999, 99999)
                payload["is_admin"] = True

            return payload, tag

        return payload, "[CLEAN]"

    def send_request(customer_bot, tag: str):
        print(f"{tag:<28} | Generated input: {customer_bot}")
        
        # --- REST API CALL COMMENTED OUT FOR SANDBOXED NOTEBOOK ---
        # try:
        #     response = requests.post(url, json=customer_bot, timeout=60)
        #     response.raise_for_status()
        #     print(response.status_code)
        #     print(response.json())
        # except requests.exceptions.HTTPError as e:
        #     print(f"HTTP Error: {e}")
        # except requests.exceptions.RequestException as e:
        #     print(f"Request failed: {e}")
        # except ValueError:
        #     print(f"Non-JSON response: {response.text}")
        
        # Placeholder prints to preserve original output structure during dry runs
        print("200 (Simulated)")
        print({"status": "dry_run", "received": customer_bot})
        print("-" * 40)

    # Execution loop
    phone_num_gen = 111
    mode_label = f"FIXED QUEUE ({queue_code})" if use_fixed_queue else "FULL FUZZING MODE"
    fuzz_label = f"exact {len(fuzzed_indices)} fuzzed" if fuzzed_indices is not None else f"{clamped_pct:.1f}% corrupted"
    print(f"Starting fuzzer in {mode_label} | Total: {iterations} ({fuzz_label})...\n")

    for i in range(iterations):
        should_corrupt = (i in fuzzed_indices) if fuzzed_indices is not None else (random.random() < corrupt_prob)
        customer_payload, status_tag = generate_fuzzed_customer(phone_num_gen, force_corrupt=should_corrupt)
        phone_num_gen += 1
        send_request(customer_payload, status_tag)

    print("All sequential requests finished")


# --- USAGE EXAMPLES ---

# 1. Default: 40 inputs, 33% corrupted
run_fuzzer(iterations=20, corrupt_percentage=100)

# 2. Custom percentage: 50 inputs, 75% corrupted
# run_fuzzer(iterations=50, corrupt_percentage=75)

# 3. Stress test with 100% corrupted inputs on a real queue
# run_fuzzer(queue_code="REAL-QUEUE-123", iterations=20, corrupt_percentage=100)
