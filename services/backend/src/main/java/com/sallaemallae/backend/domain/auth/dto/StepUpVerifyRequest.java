package com.sallaemallae.backend.domain.auth.dto;

import jakarta.validation.constraints.NotBlank;

public record StepUpVerifyRequest(
    @NotBlank(message = "인증 방식은 필수입니다.")
    String method,
    String password,
    String code
) {
}
