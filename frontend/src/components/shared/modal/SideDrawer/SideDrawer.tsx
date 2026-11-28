import * as React from "react";
import Drawer from "@mui/material/Drawer";
import CloseOutlinedIcon from "@mui/icons-material/CloseOutlined";

interface SideDrawerProps {
  title: string;
  open: boolean;
  setOpen: (open: boolean) => void;
  children: React.ReactNode;
}

export default function SideDrawer({ title, open, setOpen, children }: SideDrawerProps) {
  const handleClose = () => {
    setOpen(false);
  };

  return (
    <Drawer
      anchor="right"
      open={open}
      onClose={handleClose}
      PaperProps={{
        sx: {
          width: "100%",
          maxWidth: { xs: "100%", sm: "460px" },
          bgcolor: "#ffffff",
          boxShadow: "-8px 0 30px rgba(0, 0, 0, 0.08)",
          display: "flex",
          flexDirection: "column",
        },
      }}
    >
      {/* Drawer Header */}
      <div className="h-16 px-6 border-b border-gray-100 flex items-center justify-between bg-white shrink-0">
        <span className="text-xs font-semibold uppercase tracking-[0.2em] text-gray-900">
          {title}
        </span>
        <button
          onClick={handleClose}
          className="p-1 text-gray-400 hover:text-black transition-colors focus:outline-none"
          aria-label="Close bag drawer"
        >
          <CloseOutlinedIcon sx={{ fontSize: 20 }} />
        </button>
      </div>

      {/* Drawer Content Body */}
      <div className="flex-1 overflow-y-auto px-6 py-6 bg-white flex flex-col">
        {children}
      </div>
    </Drawer>
  );
}
