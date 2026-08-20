import java.util.*;
import java.io.*;
import java.nio.file.*;
import java.time.*;
import java.time.temporal.ChronoUnit;
import java.util.regex.*;

/**
 * KrishiAdvisor — Smart Stock Monitoring System
 * DSA Used:
 * 1. HashMap — O(1) stock lookup by ID
 * 2. PriorityQueue — Min-Heap: least remaining days first
 * 3. Queue (FIFO) — Notification delivery
 *
 * Run from krishi_v2/:
 * javac dsa/StockMonitor.java -d dsa
 * java -cp dsa StockMonitor
 */
public class StockMonitor {

    // Max storage days by type
    // 60-day home window, split into 4 × 15-day alert periods
    private static final Map<String, Integer> MAX_DAYS = new HashMap<>();
    static {
        MAX_DAYS.put("home",      60);   // Period 1:0-15 CRITICAL | 16-30 WARNING | 31-45 MODERATE | 46-60 OK
        MAX_DAYS.put("cold",     120);   // extended accordingly
        MAX_DAYS.put("warehouse",  90);  // extended accordingly
    }

    // ── MODEL ──────────────────────────────────────────────────────
    static class Stock implements Comparable<Stock> {
        int id;
        String cropName, cropMr, harvestDate, storageType, status;
        double quantityKg;
        int userId;
        int daysStored, maxDays, remainingDays;

        Stock(int id, String cropName, String cropMr, double quantityKg,
                String harvestDate, String storageType, String status, int userId) {
            this.id = id;
            this.cropName = cropName;
            this.cropMr = cropMr;
            this.quantityKg = quantityKg;
            this.harvestDate = harvestDate;
            this.storageType = storageType;
            this.status = status;
            this.userId = userId;
        }

        @Override
        public int compareTo(Stock o) {
            return Integer.compare(this.remainingDays, o.remainingDays);
        }

        @Override
        public String toString() {
            return String.format("Stock{id=%d,crop=%s,qty=%.1f,remaining=%d days}",
                    id, cropName, quantityKg, remainingDays);
        }
    }

    // ── Notification ───────────────────────────────────────────────
    static class Notification {
        int stockId, daysStored, maxDays, remainingDays;
        String cropName, cropMr, harvestDate, storageType, urgency, suggestion, message;
        double quantityKg;

        Notification(Stock s, String urgency, String suggestion, String message) {
            this.stockId = s.id;
            this.cropName = s.cropName;
            this.cropMr = s.cropMr;
            this.quantityKg = s.quantityKg;
            this.harvestDate = s.harvestDate;
            this.daysStored = s.daysStored;
            this.maxDays = s.maxDays;
            this.remainingDays = s.remainingDays;
            this.storageType = s.storageType;
            this.urgency = urgency;
            this.suggestion = suggestion;
            this.message = message;
        }
    }

    // ══════════════════════════════════════════════════════════════
    // DSA 1: HashMap — O(1) lookup
    // ══════════════════════════════════════════════════════════════
    private Map<Integer, Stock> stockMap = new HashMap<>();

    public void addStock(Stock s) {
        stockMap.put(s.id, s);
    }

    public Stock searchStock(int stockId) {
        return stockMap.get(stockId);
    }

    // ══════════════════════════════════════════════════════════════
    // EXPIRY CALCULATION
    // ══════════════════════════════════════════════════════════════
    public void checkExpiry(Stock s) {
        try {
            LocalDate harvest = LocalDate.parse(s.harvestDate);
            s.daysStored = (int) ChronoUnit.DAYS.between(harvest, LocalDate.now());
            s.maxDays = MAX_DAYS.getOrDefault(s.storageType.toLowerCase(), 60);
            s.remainingDays = Math.max(s.maxDays - s.daysStored, 0);
        } catch (Exception e) {
            s.daysStored = 0;
            s.maxDays = 60;
            s.remainingDays = 30;
        }
    }

    // ── 4 × 15-day alert periods (60-day total window) ─────────────
    // Period 1:  0–15 days remaining → CRITICAL  → SELL IMMEDIATELY
    // Period 2: 16–30 days remaining → WARNING   → SELL WITHIN 15 DAYS
    // Period 3: 31–45 days remaining → MODERATE  → PLAN TO SELL
    // Period 4: 46–60 days remaining → OK        → SAFE TO HOLD

    public String generateSuggestion(Stock s) {
        if (s.remainingDays <= 15)
            return "SELL IMMEDIATELY";
        if (s.remainingDays <= 30)
            return "SELL WITHIN 15 DAYS";
        if (s.remainingDays <= 45)
            return "PLAN TO SELL";
        return "SAFE TO HOLD";
    }

    public String getUrgency(Stock s) {
        if (s.remainingDays <= 15)
            return "CRITICAL";
        if (s.remainingDays <= 30)
            return "WARNING";
        if (s.remainingDays <= 45)
            return "MODERATE";
        return "OK";
    }

    private String buildMessage(Stock s, String suggestion) {
        String qty  = String.format("%.0f", s.quantityKg);
        String crop = s.cropName;
        switch (suggestion) {
            case "SELL IMMEDIATELY":
                return "[0-15 days] Only " + s.remainingDays + " day(s) left! Sell " +
                       crop + " (" + qty + "kg) NOW before spoilage. / तातडीने विका!";
            case "SELL WITHIN 15 DAYS":
                return "[16-30 days] " + s.remainingDays + " day(s) remaining. Sell " +
                       crop + " (" + qty + "kg) within 15 days. / १५ दिवसात विका.";
            case "PLAN TO SELL":
                return "[31-45 days] " + s.remainingDays + " day(s) remaining. Start planning " +
                       crop + " (" + qty + "kg) sale. / विक्रीचे नियोजन करा.";
            default:
                return "[46-60 days] " + crop + " (" + qty + "kg) safe. " +
                       s.remainingDays + " day(s) remaining — no action needed. / सुरक्षित.";
        }
    }

    // ══════════════════════════════════════════════════════════════
    // DSA 2: PriorityQueue (Min-Heap) — most urgent first
    // ══════════════════════════════════════════════════════════════
    public PriorityQueue<Stock> buildExpiryHeap(Collection<Stock> stocks) {
        PriorityQueue<Stock> heap = new PriorityQueue<>();
        for (Stock s : stocks)
            heap.offer(s);
        return heap;
    }

    // ══════════════════════════════════════════════════════════════
    // DSA 3: Queue (FIFO) — notification delivery
    // ══════════════════════════════════════════════════════════════
    public Queue<Notification> generateNotifications(PriorityQueue<Stock> heap) {
        Queue<Notification> q = new LinkedList<>();
        while (!heap.isEmpty()) {
            Stock s = heap.poll();
            String sug = generateSuggestion(s);
            q.offer(new Notification(s, getUrgency(s), sug, buildMessage(s, sug)));
        }
        return q;
    }

    // ══════════════════════════════════════════════════════════════
    // JSON READER (no external libs — regex-based)
    // ══════════════════════════════════════════════════════════════
    private static String xStr(String b, String k) {
        Matcher m = Pattern.compile("\"" + k + "\"\\s*:\\s*\"([^\"]*?)\"").matcher(b);
        return m.find() ? m.group(1) : "";
    }

    private static double xDbl(String b, String k) {
        Matcher m = Pattern.compile("\"" + k + "\"\\s*:\\s*([0-9]+\\.?[0-9]*)").matcher(b);
        return m.find() ? Double.parseDouble(m.group(1)) : 0.0;
    }

    private static int xInt(String b, String k) {
        Matcher m = Pattern.compile("\"" + k + "\"\\s*:\\s*([0-9]+)").matcher(b);
        return m.find() ? Integer.parseInt(m.group(1)) : 0;
    }

    private List<String> splitObjects(String arr) {
        List<String> res = new ArrayList<>();
        int depth = 0, start = -1;
        for (int i = 0; i < arr.length(); i++) {
            char c = arr.charAt(i);
            if (c == '{') {
                if (depth == 0)
                    start = i;
                depth++;
            } else if (c == '}') {
                depth--;
                if (depth == 0 && start >= 0) {
                    res.add(arr.substring(start, i + 1));
                    start = -1;
                }
            }
        }
        return res;
    }

    public List<Stock> readStockData(String path) throws IOException {
        String content = new String(Files.readAllBytes(Paths.get(path)));
        List<Stock> stocks = new ArrayList<>();
        int a = content.indexOf("["), z = content.lastIndexOf("]");
        if (a < 0 || z < 0)
            return stocks;
        for (String block : splitObjects(content.substring(a + 1, z))) {
            try {
                String crop = xStr(block, "crop_name"), hd = xStr(block, "harvest_date");
                if (crop.isEmpty() || hd.isEmpty())
                    continue;
                stocks.add(new Stock(xInt(block, "id"), crop, xStr(block, "crop_mr"),
                        xDbl(block, "quantity_kg"), hd, xStr(block, "storage_type"),
                        xStr(block, "status"), xInt(block, "user_id")));
            } catch (Exception e) {
                System.out.println("[WARN] Bad block: " + e.getMessage());
            }
        }
        return stocks;
    }

    // ══════════════════════════════════════════════════════════════
    // JSON WRITER (manual StringBuilder)
    // ══════════════════════════════════════════════════════════════
    private String esc(String s) {
        if (s == null)
            return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n");
    }

    public void writeToJSON(Queue<Notification> q, String path) throws IOException {
        List<Notification> list = new ArrayList<>(q);
        StringBuilder sb = new StringBuilder();
        sb.append("{\n  \"generated_at\": \"").append(LocalDate.now()).append("\",\n");
        sb.append("  \"total_alerts\": ").append(list.size()).append(",\n");
        sb.append("  \"alerts\": [\n");
        for (int i = 0; i < list.size(); i++) {
            Notification n = list.get(i);
            sb.append("    {\n");
            sb.append("      \"stock_id\": ").append(n.stockId).append(",\n");
            sb.append("      \"crop_name\": \"").append(esc(n.cropName)).append("\",\n");
            sb.append("      \"crop_mr\": \"").append(esc(n.cropMr)).append("\",\n");
            sb.append("      \"quantity_kg\": ").append(String.format("%.2f", n.quantityKg)).append(",\n");
            sb.append("      \"harvest_date\": \"").append(n.harvestDate).append("\",\n");
            sb.append("      \"days_stored\": ").append(n.daysStored).append(",\n");
            sb.append("      \"max_days\": ").append(n.maxDays).append(",\n");
            sb.append("      \"remaining_days\": ").append(n.remainingDays).append(",\n");
            sb.append("      \"storage_type\": \"").append(esc(n.storageType)).append("\",\n");
            sb.append("      \"urgency\": \"").append(n.urgency).append("\",\n");
            sb.append("      \"suggestion\": \"").append(n.suggestion).append("\",\n");
            sb.append("      \"message\": \"").append(esc(n.message)).append("\"\n");
            sb.append("    }").append(i < list.size() - 1 ? "," : "").append("\n");
        }
        sb.append("  ]\n}\n");
        Files.write(Paths.get(path), sb.toString().getBytes("UTF-8"));
        System.out.println("[JAVA] Wrote " + list.size() + " alert(s) → " + path);
    }

    // ══════════════════════════════════════════════════════════════
    // MAIN
    // ══════════════════════════════════════════════════════════════
    public static void main(String[] args) {
        System.out.println("=== KrishiAdvisor Smart Stock Monitor ===");
        String in = "dsa" + File.separator + "stock_data.json";
        String out = "dsa" + File.separator + "alerts.json";
        StockMonitor m = new StockMonitor();

        // Step 1: Read JSON
        List<Stock> stocks;
        try {
            stocks = m.readStockData(in);
            System.out.println("[1] Read " + stocks.size() + " stock(s) from " + in);
        } catch (IOException e) {
            System.out.println("[ERROR] Cannot read " + in + ": " + e.getMessage());
            return;
        }

        if (stocks.isEmpty()) {
            try {
                Files.write(Paths.get(out),
                        ("{\"generated_at\":\"" + LocalDate.now() + "\",\"total_alerts\":0,\"alerts\":[]}").getBytes());
            } catch (IOException ex) {
            }
            System.out.println("[INFO] No active stock. Empty alerts written.");
            return;
        }

        // Step 2: DSA 1 — HashMap
        System.out.println("[2] HashMap — indexing " + stocks.size() + " stock(s)...");
        for (Stock s : stocks) {
            m.checkExpiry(s);
            m.addStock(s);
        }
        if (!stocks.isEmpty()) {
            Stock demo = m.searchStock(stocks.get(0).id);
            System.out.println("    searchStock(" + stocks.get(0).id + ") → " + demo);
        }

        // Step 3: DSA 2 — PriorityQueue
        System.out.println("[3] PriorityQueue (Min-Heap) — sorting by expiry...");
        PriorityQueue<Stock> heap = m.buildExpiryHeap(m.stockMap.values());
        List<Stock> sorted = new ArrayList<>(heap);
        Collections.sort(sorted);
        for (Stock s : sorted)
            System.out.printf("    %-14s %3d days remaining → %s%n",
                    s.cropName, s.remainingDays, m.generateSuggestion(s));

        // Step 4: DSA 3 — Queue
        System.out.println("[4] FIFO Queue — generating notifications...");
        PriorityQueue<Stock> heap2 = m.buildExpiryHeap(m.stockMap.values());
        Queue<Notification> notifs = m.generateNotifications(heap2);

        // Step 5: Write output
        try {
            m.writeToJSON(notifs, out);
        } catch (IOException e) {
            System.out.println("[ERROR] Write failed: " + e.getMessage());
            return;
        }

        System.out.println("=== Done! Visit /alerts ===");
    }
}
