import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;

public class DevApiServer {
  public static void main(String[] args) throws Exception {
    HttpServer server = HttpServer.create(new InetSocketAddress("0.0.0.0", 8080), 0);
    server.createContext("/api/v1", DevApiServer::handle);
    server.start();
    System.out.println("Dev API server running at http://127.0.0.1:8080/api/v1");
  }

  private static void handle(HttpExchange exchange) throws IOException {
    Headers headers = exchange.getResponseHeaders();
    String origin = exchange.getRequestHeaders().getFirst("Origin");
    headers.add("Access-Control-Allow-Origin", origin == null ? "*" : origin);
    headers.add("Access-Control-Allow-Credentials", "true");
    headers.add("Access-Control-Allow-Headers", "Content-Type, Authorization");
    headers.add("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS");
    headers.add("Content-Type", "application/json");

    if ("OPTIONS".equalsIgnoreCase(exchange.getRequestMethod())) {
      exchange.sendResponseHeaders(204, -1);
      return;
    }

    String path = exchange.getRequestURI().getPath();
    String method = exchange.getRequestMethod();
    String body;

    if (path.equals("/api/v1") || path.equals("/api/v1/")) {
      body = "{\"message\":\"Chanakya Pulse Java API\",\"status\":\"active\"}";
    } else if (path.equals("/api/v1/health")) {
      body = "{\"status\":\"healthy\",\"service\":\"Chanakya Pulse Java API\",\"version\":\"dev\"}";
    } else if (path.equals("/api/v1/auth/login") && method.equals("POST")) {
      body = "{\"access_token\":\"demo-token\",\"token_type\":\"bearer\"}";
    } else if (path.equals("/api/v1/auth/register") && method.equals("POST")) {
      body = "{\"id\":1,\"email\":\"demo@example.com\",\"full_name\":\"Demo User\",\"is_active\":true}";
    } else if (path.equals("/api/v1/auth/me")) {
      body = "{\"id\":1,\"email\":\"demo@example.com\",\"full_name\":\"Demo User\",\"is_active\":true}";
    } else if (path.startsWith("/api/v1/stocks/batch/")) {
      body = "{\"AAPL\":" + stockJson("AAPL") + ",\"GOOGL\":" + stockJson("GOOGL") + "}";
    } else if (path.startsWith("/api/v1/stocks/search/")) {
      body = "[{\"symbol\":\"AAPL\",\"name\":\"Apple Inc.\",\"exchange\":\"NASDAQ\"}]";
    } else if (path.startsWith("/api/v1/stocks/") && path.endsWith("/history")) {
      body = "[{\"date\":\"2026-06-15\",\"open\":190.0,\"high\":195.0,\"low\":188.0,\"close\":193.5,\"volume\":1200000}]";
    } else if (path.startsWith("/api/v1/stocks/")) {
      String symbol = path.substring("/api/v1/stocks/".length()).replace("/", "").toUpperCase();
      body = stockJson(symbol);
    } else if (path.equals("/api/v1/portfolio/") || path.equals("/api/v1/portfolio")) {
      body = "{\"total_invested\":0,\"current_value\":0,\"total_gain_loss\":0,\"total_gain_loss_percent\":0,\"holdings\":[]}";
    } else if (path.equals("/api/v1/portfolio/transactions")) {
      body = method.equals("POST")
          ? "{\"id\":1,\"symbol\":\"AAPL\",\"transaction_type\":\"buy\",\"shares\":1,\"price\":193.5,\"date\":\"" + Instant.now() + "\"}"
          : "[]";
    } else {
      send(exchange, 404, "{\"detail\":\"Not found\"}");
      return;
    }

    send(exchange, 200, body);
  }

  private static String stockJson(String symbol) {
    return "{\"symbol\":\"" + symbol + "\",\"name\":\"" + symbol + " Corporation\",\"price\":193.5,"
        + "\"change\":2.1,\"change_percent\":1.1,\"volume\":1200000,\"last_updated\":\"" + Instant.now() + "\"}";
  }

  private static void send(HttpExchange exchange, int status, String body) throws IOException {
    byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
    exchange.sendResponseHeaders(status, bytes.length);
    try (OutputStream output = exchange.getResponseBody()) {
      output.write(bytes);
    }
  }
}
