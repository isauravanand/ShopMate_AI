import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import GoogleSignInButton from "../GoogleSignInButton";
import * as constants from "../../../../constants";

describe("GoogleSignInButton Component", () => {
  const originalClientId = constants.GOOGLE_CLIENT_ID;

  afterEach(() => {
    Object.defineProperty(constants, "GOOGLE_CLIENT_ID", {
      value: originalClientId,
      configurable: true,
    });
  });

  test("renders branded Continue with Google button", () => {
    render(<GoogleSignInButton onSuccess={jest.fn()} />);
    const button = screen.getByRole("button", { name: /continue with google/i });
    expect(button).toBeInTheDocument();
  });

  test("shows clear warning message when GOOGLE_CLIENT_ID is missing", () => {
    Object.defineProperty(constants, "GOOGLE_CLIENT_ID", {
      value: "",
      configurable: true,
    });

    render(<GoogleSignInButton onSuccess={jest.fn()} />);
    const warning = screen.getByText(
      /Google Sign-In requires REACT_APP_GOOGLE_CLIENT_ID to be configured in frontend\/\.env/i
    );
    expect(warning).toBeInTheDocument();
  });

  test("triggers error callback if GIS script is unavailable when clicked", () => {
    Object.defineProperty(constants, "GOOGLE_CLIENT_ID", {
      value: "962099085511-test.apps.googleusercontent.com",
      configurable: true,
    });

    const onErrorMock = jest.fn();
    render(<GoogleSignInButton onSuccess={jest.fn()} onError={onErrorMock} />);

    const button = screen.getByRole("button", { name: /continue with google/i });
    fireEvent.click(button);

    expect(onErrorMock).toHaveBeenCalledWith(
      expect.stringContaining("Google Identity Services script is not yet available")
    );
  });
});
