package com.sallaemallae.backend.domain.auth.dto;

public record StepUpVerifyResponse(
    String accessToken,
    String tokenType,
    long expiresIn
) {

  public static StepUpVerifyResponse of(String accessToken, long expiresIn) {
    return new StepUpVerifyResponse(accessToken, "Bearer", expiresIn);
  }
}
