import time
import random
import argparse
from collections import OrderedDict, deque
from typing import Dict, List, Tuple


# ===============================================================
#                         LRU CACHE
# ===============================================================
class LRUCache:
    def __init__(self, capacity: int = 1000):
        self.capacity = capacity
        self.store: "OrderedDict[Tuple[int, int], int]" = OrderedDict()

    def get(self, key: Tuple[int, int]) -> int:
        if key not in self.store:
            return -1
        self.store.move_to_end(key)
        return self.store[key]

    def put(self, key: Tuple[int, int], value: int) -> None:
        if key in self.store:
            self.store.move_to_end(key)
            self.store[key] = value
            return
        self.store[key] = value
        if len(self.store) > self.capacity:
            self.store.popitem(last=False)

    def keys_snapshot(self):
        return list(self.store.keys())

    def invalidate_key(self, key: Tuple[int, int]) -> None:
        if key in self.store:
            del self.store[key]


# ===============================================================
#                   Генератор запитів
# ===============================================================
def make_queries(n: int, q: int, hot_pool: int = 30, p_hot: float = 0.95, p_update: float = 0.03):
    hot = [(random.randint(0, n // 2), random.randint(n // 2, n - 1)) for _ in range(hot_pool)]
    queries = []
    for _ in range(q):
        if random.random() < p_update:
            idx = random.randint(0, n - 1)
            val = random.randint(1, 100)
            queries.append(("Update", idx, val))
        else:
            if random.random() < p_hot:
                left, right = random.choice(hot)
            else:
                left = random.randint(0, n - 1)
                right = random.randint(left, n - 1)
            queries.append(("Range", left, right))
    return queries


# ===============================================================
#                    API без кешу (завд.1)
# ===============================================================
def range_sum_no_cache(array: List[int], left: int, right: int) -> int:
    return sum(array[left:right + 1])


def update_no_cache(array: List[int], index: int, value: int) -> None:
    array[index] = value


# ===============================================================
#                  API з кешем LRU (завд.1)
# ===============================================================
def range_sum_with_cache(array: List[int], left: int, right: int, cache: LRUCache) -> int:
    key = (left, right)
    cached = cache.get(key)
    if cached != -1:
        return cached
    s = sum(array[left:right + 1])
    cache.put(key, s)
    return s


def update_with_cache(array: List[int], index: int, value: int, cache: LRUCache) -> None:
    array[index] = value
    for key in cache.keys_snapshot():
        L, R = key
        if L <= index <= R:
            cache.invalidate_key(key)


# ===============================================================
#                     Бенчмарк
# ===============================================================
def run_benchmark(n: int, q: int, capacity: int = 1000, seed: int = 42):
    random.seed(seed)
    array = [random.randint(1, 100) for _ in range(n)]
    queries = make_queries(n, q)

    # --- без кешу ---
    arr_no_cache = array[:]
    t0 = time.perf_counter()
    total_no_cache = 0
    for op in queries:
        if op[0] == "Range":
            _, L, R = op
            total_no_cache ^= range_sum_no_cache(arr_no_cache, L, R)
        else:
            _, idx, val = op
            update_no_cache(arr_no_cache, idx, val)
    t1 = time.perf_counter()

    # --- з LRU кешем ---
    arr_cache = array[:]
    cache = LRUCache(capacity=capacity)
    t2 = time.perf_counter()
    total_with_cache = 0
    for op in queries:
        if op[0] == "Range":
            _, L, R = op
            total_with_cache ^= range_sum_with_cache(arr_cache, L, R, cache)
        else:
            _, idx, val = op
            update_with_cache(arr_cache, idx, val, cache)
    t3 = time.perf_counter()

    arrays_equal = (arr_no_cache == arr_cache)
    return {
        "n": n,
        "q": q,
        "no_cache_time": t1 - t0,
        "with_cache_time": t3 - t2,
        "speedup": (t1 - t0) / (t3 - t2) if (t3 - t2) > 0 else float("inf"),
        "arrays_equal": arrays_equal,
        "checksum_no_cache": total_no_cache,
        "checksum_with_cache": total_with_cache,
    }


def pretty_print_benchmark(res: Dict):
    print(f"N={res['n']:,}, Q={res['q']:,}")
    print(f"Без кешу : {res['no_cache_time']:.2f} c")
    print(f"LRU-кеш  : {res['with_cache_time']:.2f} c  (прискорення ×{res['speedup']:.2f})")
    print(f"Масиви після двох прогонів ідентичні: {res['arrays_equal']}")
    print(f"[Контрольні суми XOR] no_cache={res['checksum_no_cache']}, with_cache={res['checksum_with_cache']}")
    print()


# ===============================================================
#        Sliding Window Rate Limiter (deque) — завд.2
# ===============================================================
class SlidingWindowRateLimiter:
    def __init__(self, window_size: int = 10, max_requests: int = 1):
        self.window_size = window_size
        self.max_requests = max_requests
        self.history: Dict[str, deque] = {}

    def _cleanup_window(self, user_id: str, current_time: float) -> None:
        dq = self.history.get(user_id)
        if dq is None:
            return
        threshold = current_time - self.window_size
        while dq and dq[0] <= threshold:
            dq.popleft()
        if not dq:
            self.history.pop(user_id, None)

    def can_send_message(self, user_id: str) -> bool:
        now = time.time()
        dq = self.history.get(user_id)
        if dq is None:
            return True
        self._cleanup_window(user_id, now)
        dq = self.history.get(user_id)
        if dq is None:
            return True
        return len(dq) < self.max_requests

    def record_message(self, user_id: str) -> bool:
        now = time.time()
        self._cleanup_window(user_id, now)
        if not self.can_send_message(user_id):
            return False
        dq = self.history.setdefault(user_id, deque())
        dq.append(now)
        return True

    def time_until_next_allowed(self, user_id: str) -> float:
        now = time.time()
        dq = self.history.get(user_id)
        if dq is None or len(dq) < self.max_requests:
            return 0.0
        self._cleanup_window(user_id, now)
        dq = self.history.get(user_id)
        if dq is None or len(dq) < self.max_requests:
            return 0.0
        oldest = dq[0]
        wait = (oldest + self.window_size) - now
        return max(0.0, wait)


def test_rate_limiter():
    limiter = SlidingWindowRateLimiter(window_size=10, max_requests=1)

    print("\n=== Симуляція потоку повідомлень ===")
    for message_id in range(1, 11):
        user_id = message_id % 5 + 1  # користувачі 1..5
        ok = limiter.record_message(str(user_id))
        wait = limiter.time_until_next_allowed(str(user_id))
        print(f"Повідомлення {message_id:2d} | Користувач {user_id} | "
              f"{'✓' if ok else f'× (очікування {wait:.1f}с)'}")
        time.sleep(random.uniform(0.1, 1.0))

    print("\nОчікуємо 4 секунди...")
    time.sleep(4)

    print("\n=== Нова серія повідомлень після очікування ===")
    for message_id in range(11, 21):
        user_id = message_id % 5 + 1
        ok = limiter.record_message(str(user_id))
        wait = limiter.time_until_next_allowed(str(user_id))
        print(f"Повідомлення {message_id:2d} | Користувач {user_id} | "
              f"{'✓' if ok else f'× (очікування {wait:.1f}с)'}")
        time.sleep(random.uniform(0.1, 1.0))


# ===============================================================
#                            MAIN
# ===============================================================
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=20_000, help="Розмір масиву (за замовчуванням 20_000)")
    parser.add_argument("--q", type=int, default=10_000, help="Кількість запитів (за замовчуванням 10_000)")
    parser.add_argument("--capacity", type=int, default=1000, help="Ємність LRU кешу (за замовчуванням 1000)")
    parser.add_argument("--full", action="store_true", help="Запустити повний тест N=100_000, Q=50_000")
    parser.add_argument("--rate", action="store_true", help="Запустити тільки демо rate limiter")
    args = parser.parse_args()

    if args.full:
        n, q = 100_000, 50_000
    else:
        n, q = args.n, args.q

    if not args.rate:
        print("=== БЕНЧМАРК Range/Update з/без LRU-кешу ===")
        res = run_benchmark(n=n, q=q, capacity=args.capacity)
        pretty_print_benchmark(res)

    print("=== Демонстрація Sliding Window Rate Limiter ===")
    test_rate_limiter()


if __name__ == "__main__":
    main()