package com.chanakyapulse.controller;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/stocks")
public class StockController {
  @GetMapping("/{symbol}")
  public Map<String, Object> stock(@PathVariable String symbol) {
    return stockPayload(symbol);
  }

  @GetMapping("/{symbol}/history")
  public List<Map<String, Object>> history(@PathVariable String symbol, @RequestParam(defaultValue = "1mo") String period) {
    Random random = new Random(symbol.toUpperCase().hashCode());
    double price = basePrice(symbol);
    return IntStream.range(0, 30)
        .mapToObj(index -> {
          double open = price + random.nextDouble(-3, 3);
          double close = open + random.nextDouble(-2, 2);
          double high = Math.max(open, close) + random.nextDouble(0, 2);
          double low = Math.min(open, close) - random.nextDouble(0, 2);
          return Map.<String, Object>of(
              "date", LocalDate.now().minusDays(29L - index).toString(),
              "open", round(open),
              "high", round(high),
              "low", round(low),
              "close", round(close),
              "volume", 1_000_000 + random.nextInt(2_000_000));
        })
        .toList();
  }

  @GetMapping("/search/{query}")
  public List<Map<String, Object>> search(@PathVariable String query) {
    String q = query.toUpperCase();
    return List.of(
        Map.of("symbol", q, "name", q + " Corporation", "exchange", "NASDAQ"),
        Map.of("symbol", q + ".NS", "name", q + " India", "exchange", "NSE"));
  }

  @GetMapping("/batch/{symbols}")
  public Map<String, Map<String, Object>> batch(@PathVariable String symbols) {
    return Arrays.stream(symbols.split(","))
        .map(String::trim)
        .filter(symbol -> !symbol.isBlank())
        .collect(Collectors.toMap(
            symbol -> symbol.toUpperCase(),
            symbol -> stockPayload(symbol)));
  }

  private Map<String, Object> stockPayload(String symbol) {
    double price = basePrice(symbol);
    double change = round((symbol.hashCode() % 500) / 100.0);
    return Map.of(
        "symbol", symbol.toUpperCase(),
        "name", symbol.toUpperCase() + " Corporation",
        "price", price,
        "change", change,
        "change_percent", round(change / price * 100),
        "volume", 1_500_000,
        "last_updated", Instant.now().toString());
  }

  private double basePrice(String symbol) {
    return round(100 + Math.abs(symbol.toUpperCase().hashCode() % 20_000) / 100.0);
  }

  private double round(double value) {
    return Math.round(value * 100.0) / 100.0;
  }
}
