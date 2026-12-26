package com.chanakyapulse.controller;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {
  private final Map<String, UserRecord> users = new ConcurrentHashMap<>();
  private final Map<String, UserRecord> sessions = new ConcurrentHashMap<>();

  @PostMapping("/register")
  @ResponseStatus(HttpStatus.CREATED)
  public Map<String, Object> register(@Valid @RequestBody RegisterRequest request) {
    UserRecord user = new UserRecord(request.email(), request.password(), request.full_name());
    users.put(request.email().toLowerCase(), user);
    return userResponse(user);
  }

  @PostMapping("/login")
  public Map<String, Object> login(@Valid @RequestBody LoginRequest request) {
    String email = request.username().toLowerCase();
    UserRecord user = users.computeIfAbsent(email, key -> new UserRecord(email, request.password(), "Demo User"));
    if (!user.password().equals(request.password())) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid email or password");
    }
    String token = "demo-token-" + Math.abs(email.hashCode());
    sessions.put(token, user);
    return Map.of("access_token", token, "token_type", "bearer");
  }

  @GetMapping("/me")
  public Map<String, Object> me(@RequestHeader(value = "Authorization", required = false) String authorization) {
    if (authorization == null || !authorization.startsWith("Bearer ")) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Missing bearer token");
    }
    UserRecord user = sessions.get(authorization.substring("Bearer ".length()));
    if (user == null) {
      throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Invalid bearer token");
    }
    return userResponse(user);
  }

  private Map<String, Object> userResponse(UserRecord user) {
    return Map.of(
        "id", Math.abs(user.email().hashCode()),
        "email", user.email(),
        "full_name", user.fullName() == null ? "" : user.fullName(),
        "is_active", true);
  }

  record RegisterRequest(@Email @NotBlank String email, @NotBlank String password, String full_name) {}

  record LoginRequest(@Email @NotBlank String username, @NotBlank String password) {}

  record UserRecord(String email, String password, String fullName) {}
}
