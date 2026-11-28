import React, { useEffect, useRef, useState } from "react";
import { Button, Alert, Box } from "@mui/material";
import { GOOGLE_CLIENT_ID } from "../../../constants";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: any) => void;
          renderButton: (parent: HTMLElement, options: any) => void;
          prompt: () => void;
        };
      };
    };
  }
}

interface GoogleSignInButtonProps {
  onSuccess: (credential: string) => Promise<void> | void;
  onError?: (error: string) => void;
  disabled?: boolean;
}

export default function GoogleSignInButton({
  onSuccess,
  onError,
  disabled = false,
}: GoogleSignInButtonProps) {
  const buttonRef = useRef<HTMLDivElement>(null);
  const [gisLoaded, setGisLoaded] = useState(false);
  const [warning, setWarning] = useState<string | null>(null);

  const onSuccessRef = useRef(onSuccess);
  onSuccessRef.current = onSuccess;
  const onErrorRef = useRef(onError);
  onErrorRef.current = onError;

  // Proactively warn if client ID is missing in environment
  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) {
      setWarning(
        "Google Sign-In requires REACT_APP_GOOGLE_CLIENT_ID to be configured in frontend/.env"
      );
    } else {
      setWarning(null);
    }
  }, []);

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID) {
      return;
    }

    let checkInterval: NodeJS.Timeout | null = null;

    const initGis = () => {
      if (window.google?.accounts?.id && GOOGLE_CLIENT_ID) {
        try {
          window.google.accounts.id.initialize({
            client_id: GOOGLE_CLIENT_ID,
            callback: async (response: any) => {
              if (response?.credential) {
                try {
                  await onSuccessRef.current(response.credential);
                } catch (err: any) {
                  onErrorRef.current?.(err?.message || "Google authentication failed");
                }
              } else {
                onErrorRef.current?.("No credential received from Google");
              }
            },
          });

          if (buttonRef.current) {
            buttonRef.current.innerHTML = "";
            window.google.accounts.id.renderButton(buttonRef.current, {
              theme: "outline",
              size: "large",
              width: 350,
              text: "continue_with",
              shape: "rectangular",
              logo_alignment: "left",
            });
            setGisLoaded(true);
          }
        } catch (err: any) {
          console.error("GIS initialization error:", err);
        }
      }
    };

    // If already loaded
    if (window.google?.accounts?.id) {
      initGis();
    } else {
      // Poll briefly for script to load
      checkInterval = setInterval(() => {
        if (window.google?.accounts?.id) {
          initGis();
          if (checkInterval) clearInterval(checkInterval);
        }
      }, 300);
    }

    return () => {
      if (checkInterval) clearInterval(checkInterval);
    };
  }, []);

  const handleFallbackClick = () => {
    if (!GOOGLE_CLIENT_ID) {
      setWarning(
        "Google Sign-In requires REACT_APP_GOOGLE_CLIENT_ID to be configured in frontend/.env"
      );
      return;
    }
    if (window.google?.accounts?.id) {
      window.google.accounts.id.prompt();
    } else {
      onError?.("Google Identity Services script is not yet available.");
    }
  };

  return (
    <Box sx={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 1 }}>
      {warning && (
        <Alert severity="info" onClose={() => setWarning(null)} sx={{ width: "100%", fontSize: "0.8rem" }}>
          {warning}
        </Alert>
      )}

      {/* Container where Google's official GIS iframe button is mounted */}
      <div
        ref={buttonRef}
        style={{
          width: "100%",
          display: gisLoaded && GOOGLE_CLIENT_ID ? "flex" : "none",
          justifyContent: "center",
        }}
      />

      {/* Branded fallback button when GIS is loading or clientId needs setup */}
      {(!gisLoaded || !GOOGLE_CLIENT_ID) && (
        <Button
          fullWidth
          variant="outlined"
          disabled={disabled}
          onClick={handleFallbackClick}
          sx={{
            py: 1.2,
            borderColor: "#dadce0",
            color: "#3c4043",
            textTransform: "none",
            fontSize: "0.95rem",
            fontWeight: 500,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 1.5,
            bgcolor: "#fff",
            "&:hover": {
              bgcolor: "#f8f9fa",
              borderColor: "#c1c4c8",
            },
          }}
        >
          <svg width="20" height="20" viewBox="0 0 24 24">
            <path
              fill="#4285F4"
              d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.66-5.17 3.66-9.17z"
            />
            <path
              fill="#34A853"
              d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.1-6.72-4.93H1.25v3.15C3.26 21.36 7.33 24 12 24z"
            />
            <path
              fill="#FBBC05"
              d="M5.28 14.27c-.25-.72-.38-1.49-.38-2.27s.13-1.55.38-2.27V6.58H1.25C.45 8.16 0 9.98 0 12c0 2.02.45 3.84 1.25 5.42l4.03-3.15z"
            />
            <path
              fill="#EA4335"
              d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.33 0 3.26 2.64 1.25 6.58l4.03 3.15c.95-2.83 3.6-4.98 6.72-4.98z"
            />
          </svg>
          Continue with Google
        </Button>
      )}
    </Box>
  );
}
