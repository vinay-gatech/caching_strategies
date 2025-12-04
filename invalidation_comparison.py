"""
Cache Invalidation Strategies Comparison Script

Compares different cache invalidation approaches:
1. TTL-based expiration
2. Write-through invalidation
3. Event-based invalidation
4. Cache-aside with manual invalidation
"""
import requests
import time
import json
from typing import Dict, List, Any

BASE_URL = "http://localhost:8000"


class InvalidationTest:
    def __init__(self, strategy_name: str):
        self.strategy_name = strategy_name
        self.results = []
    
    def create_item(self, name: str, value: int) -> int:
        """Create an item and return its ID"""
        url = f"{BASE_URL}/api/invalidation/{self.strategy_name}/items"
        data = {"name": name, "description": f"Test item for {self.strategy_name}", "value": value}
        
        try:
            response = requests.post(url, json=data, timeout=10)
            if response.status_code == 201:
                item = response.json()
                return item["id"]
        except Exception as e:
            print(f"Error creating item: {e}")
        return None
    
    def get_item(self, item_id: int) -> Dict:
        """Get an item"""
        url = f"{BASE_URL}/api/invalidation/{self.strategy_name}/items/{item_id}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            print(f"Error getting item: {e}")
        return None
    
    def update_item(self, item_id: int, name: str, value: int) -> bool:
        """Update an item"""
        url = f"{BASE_URL}/api/invalidation/{self.strategy_name}/items/{item_id}"
        data = {"name": name, "description": "Updated item", "value": value}
        
        try:
            response = requests.put(url, json=data, timeout=10)
            return response.status_code == 200
        except Exception as e:
            print(f"Error updating item: {e}")
        return False
    
    def test_cache_consistency(self, item_id: int) -> Dict[str, Any]:
        """
        Test cache consistency after updates
        
        Returns:
            Dict with test results including:
            - cache_hit_after_create: bool
            - cache_hit_after_update: bool
            - stale_data_detected: bool
            - response_times: list
        """
        results = {
            "strategy": self.strategy_name,
            "cache_hit_after_create": False,
            "cache_hit_after_update": False,
            "stale_data_detected": False,
            "response_times": [],
            "consistency_score": 0.0
        }
        
        # Step 1: Create item and measure first read
        start = time.time()
        item1 = self.get_item(item_id)
        results["response_times"].append(time.time() - start)
        
        # Step 2: Read again (should be cache hit)
        start = time.time()
        item2 = self.get_item(item_id)
        time2 = time.time() - start
        results["response_times"].append(time2)
        
        if item2 and time2 < 0.01:  # Very fast = likely cache hit
            results["cache_hit_after_create"] = True
        
        # Step 3: Update item
        self.update_item(item_id, "Updated Name", 999)
        time.sleep(0.1)  # Small delay
        
        # Step 4: Read after update (check if cache was invalidated)
        start = time.time()
        item3 = self.get_item(item_id)
        time3 = time.time() - start
        results["response_times"].append(time3)
        
        if item3:
            if item3.get("value") == 999:
                results["cache_hit_after_update"] = True
            else:
                results["stale_data_detected"] = True
        
        # Calculate consistency score
        score = 0.0
        if results["cache_hit_after_create"]:
            score += 0.3
        if results["cache_hit_after_update"]:
            score += 0.4
        if not results["stale_data_detected"]:
            score += 0.3
        results["consistency_score"] = score
        
        return results


def test_ttl_based():
    """Test TTL-based expiration"""
    print("\n📅 Testing TTL-Based Expiration...")
    test = InvalidationTest("ttl")
    
    # Create item
    item_id = test.create_item("TTL Test Item", 100)
    if not item_id:
        print("  ❌ Failed to create item")
        return None
    
    print(f"  ✅ Created item {item_id}")
    
    # Test consistency
    results = test.test_cache_consistency(item_id)
    print(f"  📊 Cache hit after create: {results['cache_hit_after_create']}")
    print(f"  📊 Cache hit after update: {results['cache_hit_after_update']}")
    print(f"  📊 Stale data detected: {results['stale_data_detected']}")
    print(f"  📊 Consistency score: {results['consistency_score']:.2f}")
    
    return results


def test_write_through():
    """Test write-through invalidation"""
    print("\n✍️  Testing Write-Through Invalidation...")
    test = InvalidationTest("write-through")
    
    # Create item
    item_id = test.create_item("Write-Through Test Item", 200)
    if not item_id:
        print("  ❌ Failed to create item")
        return None
    
    print(f"  ✅ Created item {item_id}")
    
    # Test consistency
    results = test.test_cache_consistency(item_id)
    print(f"  📊 Cache hit after create: {results['cache_hit_after_create']}")
    print(f"  📊 Cache hit after update: {results['cache_hit_after_update']}")
    print(f"  📊 Stale data detected: {results['stale_data_detected']}")
    print(f"  📊 Consistency score: {results['consistency_score']:.2f}")
    
    return results


def test_event_based():
    """Test event-based invalidation"""
    print("\n📡 Testing Event-Based Invalidation...")
    test = InvalidationTest("event-based")
    
    # Create item
    item_id = test.create_item("Event-Based Test Item", 300)
    if not item_id:
        print("  ❌ Failed to create item")
        return None
    
    print(f"  ✅ Created item {item_id}")
    
    # Test consistency
    results = test.test_cache_consistency(item_id)
    print(f"  📊 Cache hit after create: {results['cache_hit_after_create']}")
    print(f"  📊 Cache hit after update: {results['cache_hit_after_update']}")
    print(f"  📊 Stale data detected: {results['stale_data_detected']}")
    print(f"  📊 Consistency score: {results['consistency_score']:.2f}")
    
    return results


def test_cache_aside():
    """Test cache-aside with manual invalidation"""
    print("\n🔧 Testing Cache-Aside with Manual Invalidation...")
    test = InvalidationTest("cache-aside")
    
    # Create item
    item_id = test.create_item("Cache-Aside Test Item", 400)
    if not item_id:
        print("  ❌ Failed to create item")
        return None
    
    print(f"  ✅ Created item {item_id}")
    
    # Test consistency
    results = test.test_cache_consistency(item_id)
    print(f"  📊 Cache hit after create: {results['cache_hit_after_create']}")
    print(f"  📊 Cache hit after update: {results['cache_hit_after_update']}")
    print(f"  📊 Stale data detected: {results['stale_data_detected']}")
    print(f"  📊 Consistency score: {results['consistency_score']:.2f}")
    
    # Test manual invalidation
    print("\n  🧪 Testing manual invalidation...")
    url = f"{BASE_URL}/api/invalidation/cache-aside/items/{item_id}/invalidate"
    try:
        response = requests.delete(url, timeout=10)
        if response.status_code == 200:
            print("  ✅ Manual invalidation successful")
            
            # Verify cache was cleared
            start = time.time()
            item = test.get_item(item_id)
            time_taken = time.time() - start
            
            if time_taken > 0.01:  # Slower = cache miss, fetched from DB
                print("  ✅ Cache was invalidated (cache miss detected)")
            else:
                print("  ⚠️  Cache might still be present")
        else:
            print(f"  ❌ Manual invalidation failed: {response.status_code}")
    except Exception as e:
        print(f"  ❌ Error during manual invalidation: {e}")
    
    return results


def print_comparison_table(results: List[Dict[str, Any]]):
    """Print comparison table of all strategies"""
    print("\n" + "="*100)
    print("CACHE INVALIDATION STRATEGIES COMPARISON")
    print("="*100)
    
    print(f"\n{'Strategy':<30} {'Cache Hit (Create)':<25} {'Cache Hit (Update)':<25} {'Stale Data':<15} {'Consistency':<15}")
    print("-" * 100)
    
    for result in results:
        if result:
            strategy = result['strategy'].replace('-', ' ').title()
            cache_hit_create = "✅ Yes" if result['cache_hit_after_create'] else "❌ No"
            cache_hit_update = "✅ Yes" if result['cache_hit_after_update'] else "❌ No"
            stale_data = "⚠️  Yes" if result['stale_data_detected'] else "✅ No"
            consistency = f"{result['consistency_score']:.2f}"
            
            print(f"{strategy:<30} {cache_hit_create:<25} {cache_hit_update:<25} {stale_data:<15} {consistency:<15}")
    
    print("\n" + "="*100)
    print("\n📝 Strategy Characteristics:")
    print("\n1. TTL-Based Expiration:")
    print("   ✅ Simple to implement")
    print("   ✅ No manual invalidation needed")
    print("   ⚠️  May serve stale data until expiration")
    print("   ⚠️  Less control over cache lifecycle")
    
    print("\n2. Write-Through Invalidation:")
    print("   ✅ Cache always consistent with database")
    print("   ✅ Automatic invalidation on writes")
    print("   ⚠️  Slightly slower writes (two operations)")
    print("   ✅ Best for consistency-critical systems")
    
    print("\n3. Event-Based Invalidation:")
    print("   ✅ Decoupled across distributed systems")
    print("   ✅ Multiple instances can listen")
    print("   ✅ Scalable for microservices")
    print("   ⚠️  More complex to implement")
    print("   ⚠️  Requires pub/sub infrastructure")
    
    print("\n4. Cache-Aside with Manual Invalidation:")
    print("   ✅ Full control over cache lifecycle")
    print("   ✅ Flexible invalidation patterns")
    print("   ✅ Application manages cache explicitly")
    print("   ⚠️  Requires careful invalidation logic")
    print("   ⚠️  Risk of forgetting to invalidate")
    
    print("\n" + "="*100)


def run_comparison():
    """Run comparison of all invalidation strategies"""
    print("="*100)
    print("CACHE INVALIDATION STRATEGIES COMPARISON TEST")
    print("="*100)
    print("\n⚠️  Make sure the FastAPI server is running on http://localhost:8000")
    print("⚠️  Make sure Postgres and Redis are running (docker-compose up -d)\n")
    
    input("Press Enter to start comparison tests...")
    
    all_results = []
    
    # Test each strategy
    results_ttl = test_ttl_based()
    all_results.append(results_ttl)
    
    results_write_through = test_write_through()
    all_results.append(results_write_through)
    
    results_event = test_event_based()
    all_results.append(results_event)
    
    results_cache_aside = test_cache_aside()
    all_results.append(results_cache_aside)
    
    # Print comparison
    print_comparison_table(all_results)
    
    # Save results
    with open("invalidation_comparison_results.json", "w") as f:
        json.dump(all_results, f, indent=2)
    
    print("\n💾 Detailed results saved to invalidation_comparison_results.json")
    print("✅ Comparison tests completed!")


if __name__ == "__main__":
    run_comparison()

