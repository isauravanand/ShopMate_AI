import React, { createContext, useContext, useState } from "react";
import { BackendProduct } from "../api/productApi";

interface ComparisonContextType {
  selectedProducts: BackendProduct[];
  toggleProduct: (product: BackendProduct) => void;
  clearSelected: () => void;
  isComparingModalOpen: boolean;
  setIsComparingModalOpen: (open: boolean) => void;
  isProductSelected: (productId: number) => boolean;
}

const ComparisonContext = createContext<ComparisonContextType | undefined>(undefined);

export const ComparisonProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [selectedProducts, setSelectedProducts] = useState<BackendProduct[]>([]);
  const [isComparingModalOpen, setIsComparingModalOpen] = useState(false);

  const isProductSelected = (productId: number) => {
    return selectedProducts.some((p) => p.id === productId);
  };

  const toggleProduct = (product: BackendProduct) => {
    setSelectedProducts((prev) => {
      const exists = prev.some((p) => p.id === product.id);
      if (exists) {
        return prev.filter((p) => p.id !== product.id);
      }
      if (prev.length >= 3) {
        alert("You can compare up to 3 products at a time.");
        return prev;
      }
      return [...prev, product];
    });
  };

  const clearSelected = () => {
    setSelectedProducts([]);
  };

  return (
    <ComparisonContext.Provider
      value={{
        selectedProducts,
        toggleProduct,
        clearSelected,
        isComparingModalOpen,
        setIsComparingModalOpen,
        isProductSelected,
      }}
    >
      {children}
    </ComparisonContext.Provider>
  );
};

export const useComparison = () => {
  const context = useContext(ComparisonContext);
  if (!context) {
    throw new Error("useComparison must be used within a ComparisonProvider");
  }
  return context;
};
