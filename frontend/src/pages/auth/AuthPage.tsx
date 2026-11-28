import React from "react";

type Props = {
  children: React.ReactNode;
};

export default function AuthPage({ children }: Props) {
  return (
    <div className="w-full min-h-[calc(100vh-160px)] bg-[#fafafa] flex items-center justify-center py-16 px-4">
      <div className="w-full max-w-md bg-white border border-gray-100 p-8 sm:p-10 shadow-[0_4px_24px_rgba(0,0,0,0.02)]">
        {children}
      </div>
    </div>
  );
}
