package com.chanakyapulse.controller;

import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1")
public class HealthController {
  @GetMapping("/health")
  public Map<String, Object> health() {
    return Map.of(
        "status", "healthy",
        "service", "Chanakya Pulse Spring Boot Backend",
        "version", "0.1.0",
        "features", List.of("authentication", "stocks", "portfolio"));
  }
}
