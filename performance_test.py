"""
Performance Testing Script
Compares caching strategies (Read-Through, Write-Through) vs DB-only operations
"""
import requests
import time
import statistics
from typing import List, Dict, Any, Tuple
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "http://localhost:8000"


class PerformanceMetrics:
    def __init__(self, strategy_name: str):
        self.strategy_name = strategy_name
        self.latencies: List[float] = []
        self.errors: int = 0
        self.total_requests: int = 0
        self.start_time: float = 0
        self.end_time: float = 0

    def add_latency(self, latency: float):
        self.latencies.append(latency)
        self.total_requests += 1

    def add_error(self):
        self.errors += 1
        self.total_requests += 1

    def get_stats(self) -> Dict[str, Any]:
        if not self.latencies:
            return {
                "strategy": self.strategy_name,
                "total_requests": self.total_requests,
                "errors": self.errors,
                "success_rate": 0.0,
                "avg_latency_ms": 0.0,
                "min_latency_ms": 0.0,
                "max_latency_ms": 0.0,
                "median_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "p99_latency_ms": 0.0,
                "throughput_req_per_sec": 0.0,
                "total_time_sec": 0.0
            }

        total_time = self.end_time - self.start_time if self.end_time > self.start_time else 0
        throughput = len(self.latencies) / total_time if total_time > 0 else 0

        sorted_latencies = sorted(self.latencies)
        p95_index = int(len(sorted_latencies) * 0.95)
        p99_index = int(len(sorted_latencies) * 0.99)

        return {
            "strategy": self.strategy_name,
            "total_requests": self.total_requests,
            "successful_requests": len(self.latencies),
            "errors": self.errors,
            "success_rate": (len(self.latencies) / self.total_requests * 100) if self.total_requests > 0 else 0.0,
            "avg_latency_ms": statistics.mean(self.latencies) * 1000,
            "min_latency_ms": min(self.latencies) * 1000,
            "max_latency_ms": max(self.latencies) * 1000,
            "median_latency_ms": statistics.median(self.latencies) * 1000,
            "p95_latency_ms": sorted_latencies[p95_index] * 1000 if p95_index < len(sorted_latencies) else 0.0,
            "p99_latency_ms": sorted_latencies[p99_index] * 1000 if p99_index < len(sorted_latencies) else 0.0,
            "throughput_req_per_sec": throughput,
            "total_time_sec": total_time
        }


def make_request(method: str, url: str, data: Dict = None) -> Tuple[bool, float]:
    """Make HTTP request and return (success, latency)"""
    try:
        start = time.time()
        if method == "GET":
            response = requests.get(url, timeout=10)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=10)
        elif method == "PUT":
            response = requests.put(url, json=data, timeout=10)
        elif method == "DELETE":
            response = requests.delete(url, timeout=10)
        else:
            return False, 0.0

        latency = time.time() - start
        success = response.status_code in [200, 201, 204]
        return success, latency
    except Exception as e:
        print(f"Request error: {e}")
        return False, 0.0


def test_read_through(item_id: int, num_requests: int, concurrency: int) -> PerformanceMetrics:
    """Test Read-Through caching strategy"""
    metrics = PerformanceMetrics("Read-Through (with cache)")
    url = f"{BASE_URL}/api/items/{item_id}"

    def run_request():
        success, latency = make_request("GET", url)
        if success:
            metrics.add_latency(latency)
        else:
            metrics.add_error()

    metrics.start_time = time.time()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(run_request) for _ in range(num_requests)]
        for future in as_completed(futures):
            future.result()
    metrics.end_time = time.time()

    return metrics


def test_read_db_only(item_id: int, num_requests: int, concurrency: int) -> PerformanceMetrics:
    """Test DB-only read strategy"""
    metrics = PerformanceMetrics("DB-Only Read (no cache)")
    url = f"{BASE_URL}/api/items/{item_id}/db-only"

    def run_request():
        success, latency = make_request("GET", url)
        if success:
            metrics.add_latency(latency)
        else:
            metrics.add_error()

    metrics.start_time = time.time()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(run_request) for _ in range(num_requests)]
        for future in as_completed(futures):
            future.result()
    metrics.end_time = time.time()

    return metrics


def test_write_through(num_requests: int, concurrency: int) -> PerformanceMetrics:
    """Test Write-Through caching strategy"""
    metrics = PerformanceMetrics("Write-Through (with cache)")
    url = f"{BASE_URL}/api/items"

    def run_request():
        data = {
            "name": f"Test Item {time.time()}",
            "description": "Performance test item",
            "value": 100
        }
        success, latency = make_request("POST", url, data)
        if success:
            metrics.add_latency(latency)
        else:
            metrics.add_error()

    metrics.start_time = time.time()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(run_request) for _ in range(num_requests)]
        for future in as_completed(futures):
            future.result()
    metrics.end_time = time.time()

    return metrics


def test_write_db_only(num_requests: int, concurrency: int) -> PerformanceMetrics:
    """Test DB-only write strategy"""
    metrics = PerformanceMetrics("DB-Only Write (no cache)")
    url = f"{BASE_URL}/api/items/db-only"

    def run_request():
        data = {
            "name": f"Test Item {time.time()}",
            "description": "Performance test item",
            "value": 100
        }
        success, latency = make_request("POST", url, data)
        if success:
            metrics.add_latency(latency)
        else:
            metrics.add_error()

    metrics.start_time = time.time()
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(run_request) for _ in range(num_requests)]
        for future in as_completed(futures):
            future.result()
    metrics.end_time = time.time()

    return metrics


def create_test_item() -> int:
    """Create a test item and return its ID"""
    url = f"{BASE_URL}/api/items"
    data = {
        "name": "Performance Test Item",
        "description": "Item for performance testing",
        "value": 100
    }
    try:
        response = requests.post(url, json=data, timeout=10)
        if response.status_code == 201:
            item = response.json()
            return item["id"]
    except Exception as e:
        print(f"Error creating test item: {e}")
    return None


def print_comparison_table(read_metrics: List[PerformanceMetrics], write_metrics: List[PerformanceMetrics]):
    """Print formatted comparison table"""
    print("\n" + "="*100)
    print("PERFORMANCE COMPARISON RESULTS")
    print("="*100)

    if read_metrics:
        print("\n📖 READ OPERATIONS COMPARISON")
        print("-" * 100)
        print(f"{'Strategy':<30} {'Avg Latency (ms)':<20} {'P95 (ms)':<15} {'P99 (ms)':<15} {'Throughput (req/s)':<20} {'Success Rate':<15}")
        print("-" * 100)
        for metrics in read_metrics:
            stats = metrics.get_stats()
            print(f"{stats['strategy']:<30} {stats['avg_latency_ms']:<20.2f} {stats['p95_latency_ms']:<15.2f} "
                  f"{stats['p99_latency_ms']:<15.2f} {stats['throughput_req_per_sec']:<20.2f} {stats['success_rate']:<15.2f}%")

        # Calculate improvement
        if len(read_metrics) == 2:
            cache_stats = read_metrics[0].get_stats()
            db_stats = read_metrics[1].get_stats()
            latency_improvement = ((db_stats['avg_latency_ms'] - cache_stats['avg_latency_ms']) / db_stats['avg_latency_ms']) * 100
            throughput_improvement = ((cache_stats['throughput_req_per_sec'] - db_stats['throughput_req_per_sec']) / db_stats['throughput_req_per_sec']) * 100
            print(f"\n💡 Cache provides {latency_improvement:.1f}% faster average latency")
            print(f"💡 Cache provides {throughput_improvement:.1f}% higher throughput")

    if write_metrics:
        print("\n\n✍️  WRITE OPERATIONS COMPARISON")
        print("-" * 100)
        print(f"{'Strategy':<30} {'Avg Latency (ms)':<20} {'P95 (ms)':<15} {'P99 (ms)':<15} {'Throughput (req/s)':<20} {'Success Rate':<15}")
        print("-" * 100)
        for metrics in write_metrics:
            stats = metrics.get_stats()
            print(f"{stats['strategy']:<30} {stats['avg_latency_ms']:<20.2f} {stats['p95_latency_ms']:<15.2f} "
                  f"{stats['p99_latency_ms']:<15.2f} {stats['throughput_req_per_sec']:<20.2f} {stats['success_rate']:<15.2f}%")

        # Calculate improvement
        if len(write_metrics) == 2:
            cache_stats = write_metrics[0].get_stats()
            db_stats = write_metrics[1].get_stats()
            latency_improvement = ((db_stats['avg_latency_ms'] - cache_stats['avg_latency_ms']) / db_stats['avg_latency_ms']) * 100
            throughput_improvement = ((cache_stats['throughput_req_per_sec'] - db_stats['throughput_req_per_sec']) / db_stats['throughput_req_per_sec']) * 100
            print(f"\n💡 Cache provides {latency_improvement:.1f}% faster average latency")
            print(f"💡 Cache provides {throughput_improvement:.1f}% higher throughput")

    print("\n" + "="*100)


def run_performance_tests(num_reads: int = 100, num_writes: int = 50, concurrency: int = 10):
    """Run comprehensive performance tests"""
    print("🚀 Starting Performance Tests")
    print(f"   Read requests: {num_reads}")
    print(f"   Write requests: {num_writes}")
    print(f"   Concurrency: {concurrency}")
    print("\n⏳ Creating test item...")

    # Create test item
    item_id = create_test_item()
    if not item_id:
        print("❌ Failed to create test item. Make sure the API is running.")
        return

    print(f"✅ Test item created with ID: {item_id}\n")

    # Warm up cache with a few reads
    print("🔥 Warming up cache...")
    for _ in range(5):
        requests.get(f"{BASE_URL}/api/items/{item_id}", timeout=10)
    print("✅ Cache warmed up\n")

    results = {
        "read_metrics": [],
        "write_metrics": []
    }

    # Test Read Operations
    print("📖 Testing Read Operations...")
    print("   Testing Read-Through (with cache)...")
    read_through_metrics = test_read_through(item_id, num_reads, concurrency)
    results["read_metrics"].append(read_through_metrics)

    print("   Testing DB-Only Read (no cache)...")
    read_db_metrics = test_read_db_only(item_id, num_reads, concurrency)
    results["read_metrics"].append(read_db_metrics)

    # Test Write Operations
    print("\n✍️  Testing Write Operations...")
    print("   Testing Write-Through (with cache)...")
    write_through_metrics = test_write_through(num_writes, concurrency)
    results["write_metrics"].append(write_through_metrics)

    print("   Testing DB-Only Write (no cache)...")
    write_db_metrics = test_write_db_only(num_writes, concurrency)
    results["write_metrics"].append(write_db_metrics)

    # Print results
    print_comparison_table(results["read_metrics"], results["write_metrics"])

    # Save detailed results to JSON
    detailed_results = {
        "read_tests": [m.get_stats() for m in results["read_metrics"]],
        "write_tests": [m.get_stats() for m in results["write_metrics"]]
    }

    with open("performance_results.json", "w") as f:
        json.dump(detailed_results, f, indent=2)

    print("\n💾 Detailed results saved to performance_results.json")
    print("✅ Performance tests completed!")


if __name__ == "__main__":
    import sys

    # Default test parameters
    num_reads = 100
    num_writes = 50
    concurrency = 10

    # Parse command line arguments
    if len(sys.argv) > 1:
        num_reads = int(sys.argv[1])
    if len(sys.argv) > 2:
        num_writes = int(sys.argv[2])
    if len(sys.argv) > 3:
        concurrency = int(sys.argv[3])

    print("="*100)
    print("DISTRIBUTED CACHE PERFORMANCE TESTING")
    print("="*100)
    print(f"\nTest Configuration:")
    print(f"  - Read requests per test: {num_reads}")
    print(f"  - Write requests per test: {num_writes}")
    print(f"  - Concurrent threads: {concurrency}")
    print(f"  - API Base URL: {BASE_URL}")
    print("\n⚠️  Make sure the FastAPI server is running on http://localhost:8000")
    print("⚠️  Make sure Postgres and Redis are running (docker-compose up -d)\n")

    input("Press Enter to start tests...")

    run_performance_tests(num_reads, num_writes, concurrency)

