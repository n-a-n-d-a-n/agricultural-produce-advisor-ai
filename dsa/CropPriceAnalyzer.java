import java.util.*;

/**
 * ╔══════════════════════════════════════════════════════════════╗
 * ║   KrishiAdvisor — Java DSA Module                           ║
 * ║   CropPriceAnalyzer.java                                    ║
 * ║                                                             ║
 * ║   DSA Concepts Used:                                        ║
 * ║   1. Segment Tree  — O(log n) range price queries           ║
 * ║   2. Merge Sort    — Sort strategies by profit              ║
 * ║   3. Priority Queue (Min-Heap) — Top-K strategies          ║
 * ║   4. Stack         — Undo stock operations                  ║
 * ║   5. Queue         — FIFO selling order                     ║
 * ║   6. HashMap       — Crop price history lookup              ║
 * ║   7. Binary Search — Find closest target price month        ║
 * ╚══════════════════════════════════════════════════════════════╝
 */
public class CropPriceAnalyzer {

    // ══════════════════════════════════════════════════════════════
    //  MODEL: Strategy — represents a sell/store/process option
    // ══════════════════════════════════════════════════════════════
    static class Strategy implements Comparable<Strategy> {
        String name;
        double profit;
        int    months;
        String risk;

        Strategy(String name, double profit, int months, String risk) {
            this.name   = name;
            this.profit = profit;
            this.months = months;
            this.risk   = risk;
        }

        @Override
        public int compareTo(Strategy other) {
            return Double.compare(other.profit, this.profit); // descending
        }

        @Override
        public String toString() {
            return String.format("  %-25s | Profit=₹%6.0f | Hold=%d mo | Risk=%-6s",
                    name, profit, months, risk);
        }
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 1: SEGMENT TREE — Range Max / Min / Sum price queries
    //  Time: Build O(n), Query O(log n)
    //  Use case: "What is the peak price for onion in months 4–8?"
    //            Used by the auto-reminder system to find best window
    // ══════════════════════════════════════════════════════════════
    static class SegmentTree {
        int      n;
        double[] prices;
        double[] maxTree;
        double[] minTree;
        double[] sumTree;

        SegmentTree(double[] prices) {
            this.n       = prices.length;
            this.prices  = prices.clone();
            this.maxTree = new double[4 * n];
            this.minTree = new double[4 * n];
            this.sumTree = new double[4 * n];
            build(1, 0, n - 1);
        }

        // Build segment tree recursively — O(n)
        void build(int node, int start, int end) {
            if (start == end) {
                maxTree[node] = prices[start];
                minTree[node] = prices[start];
                sumTree[node] = prices[start];
            } else {
                int mid = (start + end) / 2;
                build(2 * node,     start, mid);
                build(2 * node + 1, mid + 1, end);
                maxTree[node] = Math.max(maxTree[2 * node], maxTree[2 * node + 1]);
                minTree[node] = Math.min(minTree[2 * node], minTree[2 * node + 1]);
                sumTree[node] = sumTree[2 * node] + sumTree[2 * node + 1];
            }
        }

        // Range max query — O(log n)
        double queryMax(int node, int start, int end, int l, int r) {
            if (r < start || end < l) return Double.NEGATIVE_INFINITY;
            if (l <= start && end <= r) return maxTree[node];
            int mid = (start + end) / 2;
            return Math.max(queryMax(2 * node, start, mid, l, r),
                            queryMax(2 * node + 1, mid + 1, end, l, r));
        }

        // Range min query — O(log n)
        double queryMin(int node, int start, int end, int l, int r) {
            if (r < start || end < l) return Double.POSITIVE_INFINITY;
            if (l <= start && end <= r) return minTree[node];
            int mid = (start + end) / 2;
            return Math.min(queryMin(2 * node, start, mid, l, r),
                            queryMin(2 * node + 1, mid + 1, end, l, r));
        }

        // Range sum query — O(log n)
        double querySum(int node, int start, int end, int l, int r) {
            if (r < start || end < l) return 0;
            if (l <= start && end <= r) return sumTree[node];
            int mid = (start + end) / 2;
            return querySum(2 * node, start, mid, l, r) +
                   querySum(2 * node + 1, mid + 1, end, l, r);
        }

        // Public API (1-indexed months for farmer friendliness)
        double rangeMax(int l, int r)  { return queryMax(1, 0, n-1, l-1, r-1); }
        double rangeMin(int l, int r)  { return queryMin(1, 0, n-1, l-1, r-1); }
        double rangeAvg(int l, int r)  { return querySum(1, 0, n-1, l-1, r-1) / (r - l + 1); }

        // Find which month (1-indexed) has the peak price in [l, r]
        int bestSellMonth(int l, int r) {
            double maxVal = rangeMax(l, r);
            for (int i = l - 1; i <= r - 1; i++) {
                if (Math.abs(prices[i] - maxVal) < 0.001) return i + 1;
            }
            return l;
        }

        // Point update — O(log n)
        void update(int node, int start, int end, int idx, double val) {
            if (start == end) {
                prices[idx]   = val;
                maxTree[node] = val;
                minTree[node] = val;
                sumTree[node] = val;
            } else {
                int mid = (start + end) / 2;
                if (idx <= mid) update(2 * node,     start, mid,     idx, val);
                else            update(2 * node + 1, mid+1, end,     idx, val);
                maxTree[node] = Math.max(maxTree[2*node], maxTree[2*node+1]);
                minTree[node] = Math.min(minTree[2*node], minTree[2*node+1]);
                sumTree[node] = sumTree[2*node] + sumTree[2*node+1];
            }
        }
        void update(int month, double val) { update(1, 0, n-1, month-1, val); }
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 2: MERGE SORT — Sort strategies by profit (descending)
    //  Time: O(n log n)  Space: O(n)
    // ══════════════════════════════════════════════════════════════
    static void mergeSort(List<Strategy> list, int lo, int hi) {
        if (lo >= hi) return;
        int mid = (lo + hi) / 2;
        mergeSort(list, lo,    mid);
        mergeSort(list, mid+1, hi);
        merge(list, lo, mid, hi);
    }

    static void merge(List<Strategy> list, int lo, int mid, int hi) {
        List<Strategy> temp = new ArrayList<>();
        int i = lo, j = mid + 1;
        while (i <= mid && j <= hi) {
            if (list.get(i).profit >= list.get(j).profit) temp.add(list.get(i++));
            else                                           temp.add(list.get(j++));
        }
        while (i <= mid) temp.add(list.get(i++));
        while (j <= hi)  temp.add(list.get(j++));
        for (int k = lo; k <= hi; k++) list.set(k, temp.get(k - lo));
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 3: PRIORITY QUEUE (Min-Heap) — Top-K best strategies
    //  Time: O(n log k)
    // ══════════════════════════════════════════════════════════════
    static List<Strategy> topKStrategies(List<Strategy> all, int k) {
        // Min-heap: smallest profit at top, so we keep only top-k
        PriorityQueue<Strategy> heap = new PriorityQueue<>(
            Comparator.comparingDouble(s -> s.profit)
        );
        for (Strategy s : all) {
            heap.offer(s);
            if (heap.size() > k) heap.poll(); // remove smallest
        }
        List<Strategy> result = new ArrayList<>(heap);
        result.sort(Collections.reverseOrder()); // descending
        return result;
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 4: STACK — Undo history for stock operations
    //  Time: O(1) push / pop
    // ══════════════════════════════════════════════════════════════
    static class StockHistory {
        Deque<String> stack = new ArrayDeque<>();

        void addOp(String op) {
            stack.push(op);
            System.out.println("  ✅ Added: " + op);
        }

        void undo() {
            if (stack.isEmpty()) { System.out.println("  ℹ️  Nothing to undo"); return; }
            System.out.println("  ↩️  Undone: " + stack.pop());
        }

        int size() { return stack.size(); }
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 5: QUEUE — FIFO sell order (first added → first sold)
    //  Time: O(1) enqueue / dequeue
    // ══════════════════════════════════════════════════════════════
    static class SellQueue {
        Queue<String> queue = new LinkedList<>();

        void enqueue(String entry) {
            queue.offer(entry);
            System.out.println("  ➕ Queued: " + entry);
        }

        void processNext() {
            String entry = queue.poll();
            if (entry != null) System.out.println("  🏪 Selling: " + entry);
            else               System.out.println("  ℹ️  Queue empty");
        }
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 6: HASHMAP — Crop price DB (name → 12-month prices)
    //  Time: O(1) average lookup
    // ══════════════════════════════════════════════════════════════
    static final Map<String, double[]> PRICE_DB = new HashMap<>();

    static {
        // 12 months Jan–Dec price history (₹/kg)
        PRICE_DB.put("onion",   new double[]{10,11,13,16,20,28,22,18,15,12,10, 9});
        PRICE_DB.put("tomato",  new double[]{15,12,10, 9,11,19,26,17,14,10,11,14});
        PRICE_DB.put("mango",   new double[]{30,25,22,18,14,16,20,25,33,39,36,31});
        PRICE_DB.put("potato",  new double[]{13,12,11,11,11,13,14,15,15,14,13,12});
    }

    // ══════════════════════════════════════════════════════════════
    //  DSA 7: BINARY SEARCH — Find first month with price >= target
    //  Time: O(log n)
    // ══════════════════════════════════════════════════════════════
    static int binarySearchTargetMonth(double[] sortedPrices, double target) {
        int lo = 0, hi = sortedPrices.length - 1, ans = -1;
        while (lo <= hi) {
            int mid = (lo + hi) / 2;
            if (sortedPrices[mid] >= target) { ans = mid; hi = mid - 1; }
            else                               lo = mid + 1;
        }
        return ans; // index in sorted array, or -1 if not found
    }

    // ══════════════════════════════════════════════════════════════
    //  MAIN — Demo all 7 DSA concepts with KrishiAdvisor data
    // ══════════════════════════════════════════════════════════════
    public static void main(String[] args) {
        System.out.println("╔══════════════════════════════════════════════════════╗");
        System.out.println("║     KrishiAdvisor — Java DSA Module Demo             ║");
        System.out.println("╚══════════════════════════════════════════════════════╝\n");

        // ── DSA 1: Segment Tree ──────────────────────────────────────
        System.out.println("━━━ DSA 1: Segment Tree — Range Price Queries ━━━");
        for (String crop : new String[]{"onion", "tomato", "mango", "potato"}) {
            double[] prices = PRICE_DB.get(crop);
            SegmentTree st  = new SegmentTree(prices);

            double maxMonsoon = st.rangeMax(6, 9);   // June–Sep
            double minRabi    = st.rangeMin(10, 12); // Oct–Dec
            double avgYear    = st.rangeAvg(1, 12);  // Full year
            int    bestSell   = st.bestSellMonth(1, 12);

            System.out.printf("  %-8s | MaxMonsoon=₹%4.0f | MinRabi=₹%4.0f | AvgYear=₹%5.1f | BestSell=Month%2d%n",
                crop, maxMonsoon, minRabi, avgYear, bestSell);

            // Demo: update price and re-query (point update, O(log n))
            st.update(6, prices[5] * 1.15); // 15% price jump in June
            System.out.printf("  %-8s [after June +15%%] → Max(Jun-Sep)=₹%.0f%n",
                crop, st.rangeMax(6, 9));
        }

        // ── DSA 2: Merge Sort ────────────────────────────────────────
        System.out.println("\n━━━ DSA 2: Merge Sort — Strategies by Profit ━━━");
        List<Strategy> strategies = new ArrayList<>(Arrays.asList(
            new Strategy("Sell Now",       850,  0, "Low"),
            new Strategy("Store 1 Month", 1200,  1, "Low"),
            new Strategy("Store 2 Month", 1800,  2, "Medium"),
            new Strategy("Store 3 Month", 1400,  3, "High"),
            new Strategy("Process Crop",  2200,  0, "Low")
        ));
        System.out.println("  Before sort:");
        strategies.forEach(s -> System.out.println("  " + s.name + " ₹" + s.profit));
        mergeSort(strategies, 0, strategies.size() - 1);
        System.out.println("  After sort (best profit first):");
        strategies.forEach(s -> System.out.println(s));

        // ── DSA 3: Priority Queue (Min-Heap) ─────────────────────────
        System.out.println("\n━━━ DSA 3: Priority Queue — Top-3 Strategies ━━━");
        List<Strategy> top3 = topKStrategies(strategies, 3);
        System.out.println("  Top 3 recommended strategies:");
        top3.forEach(s -> System.out.println("  🏆" + s));

        // ── DSA 4: Stack ──────────────────────────────────────────────
        System.out.println("\n━━━ DSA 4: Stack — Stock Operation Undo History ━━━");
        StockHistory history = new StockHistory();
        history.addOp("Added 500 kg Onion @ ₹12/kg");
        history.addOp("Added 200 kg Tomato @ ₹15/kg");
        history.addOp("Added 100 kg Mango @ ₹35/kg");
        System.out.println("  Stack size = " + history.size());
        history.undo(); // Undo mango
        history.undo(); // Undo tomato
        System.out.println("  Stack size after undo = " + history.size());

        // ── DSA 5: Queue ──────────────────────────────────────────────
        System.out.println("\n━━━ DSA 5: Queue — FIFO Sell Order ━━━");
        SellQueue sq = new SellQueue();
        sq.enqueue("Ramesh Patil  — 200 kg Onion (stored Jan 1)");
        sq.enqueue("Suresh Desai  — 150 kg Tomato (stored Jan 3)");
        sq.enqueue("Mahesh Shinde — 300 kg Potato (stored Jan 5)");
        System.out.println("  Processing in FIFO order:");
        sq.processNext();
        sq.processNext();

        // ── DSA 6: HashMap lookup ─────────────────────────────────────
        System.out.println("\n━━━ DSA 6: HashMap — Crop Price DB Lookup ━━━");
        String[] crops = {"onion", "mango", "potato"};
        for (String c : crops) {
            double[] p = PRICE_DB.get(c); // O(1) lookup
            System.out.printf("  %-8s → Jan=₹%.0f, Jun=₹%.0f, Dec=₹%.0f%n", c, p[0], p[5], p[11]);
        }

        // ── DSA 7: Binary Search ──────────────────────────────────────
        System.out.println("\n━━━ DSA 7: Binary Search — Find Target Price Month ━━━");
        double[] onion  = PRICE_DB.get("onion").clone();
        double[] sorted = onion.clone();
        Arrays.sort(sorted);
        double target = 18.0;
        int idx = binarySearchTargetMonth(sorted, target);
        if (idx >= 0)
            System.out.printf("  Target ₹%.0f/kg → first found at sorted index %d (price=₹%.0f)%n",
                target, idx, sorted[idx]);
        else
            System.out.printf("  Target ₹%.0f/kg not available in history%n", target);

        // Summary
        System.out.println("\n╔══════════════════════════════════════════════════════╗");
        System.out.println("║  All 7 DSA concepts demonstrated successfully!       ║");
        System.out.println("║  Segment Tree → Best sell window (O log n)           ║");
        System.out.println("║  Merge Sort   → Rank strategies by profit            ║");
        System.out.println("║  Heap         → Extract top-K strategies             ║");
        System.out.println("║  Stack        → Undo farmer stock operations         ║");
        System.out.println("║  Queue        → FIFO sell processing order           ║");
        System.out.println("║  HashMap      → O(1) crop price history lookup       ║");
        System.out.println("║  Binary Search→ Find target price month              ║");
        System.out.println("╚══════════════════════════════════════════════════════╝");
    }
}
