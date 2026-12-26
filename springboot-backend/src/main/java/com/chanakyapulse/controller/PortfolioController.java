package com.chanakyapulse.controller;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/portfolio")
public class PortfolioController {
  private final List<Map<String, Object>> transactions = new ArrayList<>();
  private final AtomicLong ids = new AtomicLong(1);

  @GetMapping("/")
  public Map<String, Object> portfolio() {
    return Map.of("holdings", List.of(), "total_value", 0, "transactions", transactions);
  }

  @PostMapping("/transactions")
  public Map<String, Object> addTransaction(@RequestBody Map<String, Object> payload) {
    Map<String, Object> transaction = Map.of(
        "id", ids.getAndIncrement(),
        "symbol", String.valueOf(payload.getOrDefault("symbol", "")).toUpperCase(),
        "transaction_type", payload.getOrDefault("transaction_type", "buy"),
        "shares", payload.getOrDefault("shares", 0),
        "price", payload.getOrDefault("price", 0),
        "date", Instant.now().toString());
    transactions.add(transaction);
    return transaction;
  }

  @GetMapping("/transactions")
  public List<Map<String, Object>> transactions(@RequestParam(defaultValue = "50") int limit) {
    return transactions.stream().limit(limit).toList();
  }

  @DeleteMapping("/{symbol}")
  public Map<String, Object> removeHolding(@PathVariable String symbol) {
    return Map.of("status", "removed", "symbol", symbol.toUpperCase());
  }
}
