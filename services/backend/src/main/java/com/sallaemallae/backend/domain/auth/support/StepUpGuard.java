package com.sallaemallae.backend.domain.auth.support;

import com.sallaemallae.backend.domain.auth.exception.AuthErrorCode;
import com.sallaemallae.backend.global.exception.BusinessException;
import com.sallaemallae.backend.global.security.jwt.JwtAuthenticationDetails;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;

/**
 * 민감한 작업 수행 전 Step-up 인증 상태를 검증합니다.
 * authLevel이 ELEVATED이고, authTime이 지정된 시간 이내인지 확인합니다.
 */
@Component
public class StepUpGuard {

  /**
   * HIGH 민감도 작업용 (비밀번호 변경, 회원 탈퇴) — 5분 이내
   */
  public void requireHigh() {
    requireElevated(5);
  }

  /**
   * MEDIUM 민감도 작업용 (이메일 변경, 전체 로그아웃) — 15분 이내
   */
  public void requireMedium() {
    requireElevated(15);
  }

  private void requireElevated(int minutes) {
    JwtAuthenticationDetails details = getDetails();

    if (!details.isElevated()) {
      throw new BusinessException(AuthErrorCode.AUTH_STEP_UP_REQUIRED);
    }
    if (!details.isAuthTimeWithinMinutes(minutes)) {
      throw new BusinessException(AuthErrorCode.AUTH_STEP_UP_EXPIRED);
    }
  }

  private JwtAuthenticationDetails getDetails() {
    Authentication auth = SecurityContextHolder.getContext().getAuthentication();
    if (auth == null || !(auth.getDetails() instanceof JwtAuthenticationDetails details)) {
      throw new BusinessException(AuthErrorCode.AUTH_UNAUTHORIZED);
    }
    return details;
  }
}
