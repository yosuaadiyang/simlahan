import { describe, expect, it } from "vitest";
import { SubmissionError } from "redux-form";
import { getApiErrorMessage, getApiErrorTitle } from "./ApiErrorModal";
import { apiFailure } from "./apiFailure";
import { SERVER_ERROR_MESSAGE } from "./responseBody";

describe("apiFailure", () => {
  it("keeps the readable message of a server error", () => {
    const error = apiFailure({ exception: 500, message: SERVER_ERROR_MESSAGE });
    expect(getApiErrorTitle(error)).toBe("Galat server 500");
    expect(getApiErrorMessage(error)).toBe(SERVER_ERROR_MESSAGE);
  });

  it("shows why a request was refused", () => {
    const error = apiFailure({ detail: "Anda tidak berhak." });
    expect(error).toBeInstanceOf(SubmissionError);
    expect(getApiErrorTitle(error)).toBe("Permintaan gagal");
    expect(getApiErrorMessage(error)).toBe("Anda tidak berhak.");
  });

  it("does not break on an empty body", () => {
    expect(apiFailure(undefined)).toBeInstanceOf(SubmissionError);
  });
});
