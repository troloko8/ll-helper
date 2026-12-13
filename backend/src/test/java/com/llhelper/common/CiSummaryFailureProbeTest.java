package com.llhelper.common;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class CiSummaryFailureProbeTest {

    @Test
    void summaryProbe_shouldFail_whenEnabled() {
        assertThat(System.getenv("CI_SUMMARY_FAILURE_PROBE"))
                .as("The CI summary failure probe must fail when explicitly enabled")
                .isNotEqualTo("true");
    }
}
