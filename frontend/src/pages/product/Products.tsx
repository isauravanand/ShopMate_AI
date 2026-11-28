import React, { useEffect, useState, useCallback } from "react";
import { productApi, BackendProduct } from "../../api/productApi";
import ProductCard from "../../components/ui/cards/ProductCard/ProductCard";
import { CircularProgress, Alert, Pagination } from "@mui/material";
import SearchOutlinedIcon from "@mui/icons-material/SearchOutlined";
import ClearIcon from "@mui/icons-material/Clear";
import TuneIcon from "@mui/icons-material/Tune";
import SparklesIcon from "@mui/icons-material/AutoAwesomeOutlined";

export default function Products() {
  const [products, setProducts] = useState<BackendProduct[]>([]);
  const [totalCount, setTotalCount] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [page, setPage] = useState<number>(1);
  const [pageSize] = useState<number>(12);

  // Filters & sorting controls
  const [selectedCategory, setSelectedCategory] = useState<string>("All");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [sortBy, setSortBy] = useState<string>("default");

  const categories = [
    "All",
    "Smartphones",
    "Laptops",
    "Audio & Headphones",
    "Electronics",
    "Fashion",
    "Home & Kitchen",
    "Sports & Fitness",
    "Accessories",
    "Sale",
  ];

  const fetchProducts = useCallback(
    async (pageNum: number, cat: string, query: string, sort: string) => {
      setLoading(true);
      setError(null);
      try {
        let sortParam = "default";
        if (sort === "price-asc") sortParam = "price_asc";
        else if (sort === "price-desc") sortParam = "price_desc";

        const res = await productApi.searchProducts({
          q: query.trim() || undefined,
          category: cat !== "All" && cat !== "Sale" ? cat : undefined,
          on_sale_only: cat === "Sale" ? true : undefined,
          sort_by: sortParam,
          page: pageNum - 1,
          limit: pageSize,
        });

        let items = res.items || [];
        if (sort === "name-asc") {
          items = [...items].sort((a, b) => a.product_name.localeCompare(b.product_name));
        }
        setProducts(items);
        setTotalCount(res.total || 0);
      } catch (err: any) {
        console.error("Failed to fetch products:", err);
        setError(err?.message || "Failed to load products from catalog.");
      } finally {
        setLoading(false);
      }
    },
    [pageSize]
  );

  useEffect(() => {
    fetchProducts(page, selectedCategory, searchQuery, sortBy);
  }, [page, selectedCategory, searchQuery, sortBy, fetchProducts]);

  const handlePageChange = (_event: React.ChangeEvent<unknown>, value: number) => {
    setPage(value);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleCategoryChange = (cat: string) => {
    setSelectedCategory(cat);
    setPage(1);
  };

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchQuery(e.target.value);
    setPage(1);
  };

  const handleClearSearch = () => {
    setSearchQuery("");
    setPage(1);
  };

  const handleSortChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    setSortBy(e.target.value);
    setPage(1);
  };

  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));

  return (
    <div className="w-full bg-[#fbfbfb] min-h-screen pb-20">
      {/* Editorial Hero Header with AI-Native Purple/Violet Identity */}
      <section className="relative w-full bg-gradient-to-b from-[#090514] via-[#12072B] to-[#0c0a09] text-white py-12 sm:py-16 px-4 sm:px-6 lg:px-8 text-center overflow-hidden border-b border-violet-900/30">
        <div className="absolute inset-0 opacity-20 bg-[radial-gradient(#8b5cf6_1px,transparent_1px)] [background-size:20px_20px] pointer-events-none" />
        <div className="relative max-w-3xl mx-auto flex flex-col items-center">
          <span className="inline-flex items-center gap-1.5 text-[10.5px] uppercase tracking-[0.25em] font-semibold text-violet-300 mb-2.5 px-3 py-1 rounded-full bg-violet-950/70 border border-violet-500/30 shadow-xs shadow-violet-900/40">
            <SparklesIcon sx={{ fontSize: 13 }} />
            <span>AI-Native E-Commerce Atelier</span>
          </span>
          <h1 className="text-3xl sm:text-5xl font-extralight tracking-tight text-white mb-3 font-serif">
            Curated Catalog
          </h1>
          <p className="text-xs sm:text-sm text-stone-300 max-w-lg font-light leading-relaxed">
            Discover verified flagship smartphones, productivity laptops, high-fidelity audio, designer fashion, and living essentials.
          </p>
        </div>
      </section>

      {/* Control Bar: Categories, Search & Sort */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-6 pb-2">
        {/* Category Pills Navigation */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-3 scrollbar-none border-b border-gray-200/80">
          {categories.map((cat) => {
            const isSelected = selectedCategory === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => handleCategoryChange(cat)}
                className={`text-[11px] uppercase tracking-wider px-3.5 py-1.5 rounded-full transition-all whitespace-nowrap cursor-pointer font-medium ${
                  isSelected
                    ? "bg-violet-600 text-white shadow-sm shadow-violet-500/30"
                    : "bg-white text-gray-600 hover:bg-violet-50 hover:text-violet-900 border border-gray-200/60"
                }`}
              >
                {cat}
              </button>
            );
          })}
        </div>

        {/* Filter Summary & Search Row */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-4 pb-2">
          {/* Search Box */}
          <div className="relative flex-1 max-w-md">
            <SearchOutlinedIcon
              sx={{ fontSize: 17 }}
              className="absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-400 pointer-events-none"
            />
            <input
              type="text"
              placeholder="Search by model, brand, or feature..."
              value={searchQuery}
              onChange={handleSearchChange}
              className="w-full pl-9 pr-9 py-2 text-xs bg-white border border-gray-200 rounded-lg text-gray-900 placeholder:text-gray-400 focus:outline-none focus:border-stone-900 focus:ring-1 focus:ring-stone-900 shadow-2xs"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={handleClearSearch}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-black p-0.5"
                title="Clear search"
              >
                <ClearIcon sx={{ fontSize: 14 }} />
              </button>
            )}
          </div>

          {/* Result Count & Sort Selector */}
          <div className="flex items-center justify-between sm:justify-end gap-3 text-xs text-gray-500">
            <span>
              Showing <strong className="text-gray-900 font-semibold">{products.length}</strong> of{" "}
              <strong className="text-gray-900 font-semibold">{totalCount}</strong> products
            </span>

            <div className="flex items-center gap-1.5">
              <TuneIcon sx={{ fontSize: 15 }} className="text-gray-400" />
              <select
                value={sortBy}
                onChange={handleSortChange}
                className="py-1.5 px-2.5 bg-white border border-gray-200 rounded-lg text-xs text-gray-800 font-medium focus:outline-none focus:border-stone-900 shadow-2xs cursor-pointer"
              >
                <option value="default">Featured / Default</option>
                <option value="price-asc">Price: Low to High</option>
                <option value="price-desc">Price: High to Low</option>
                <option value="name-asc">Alphabetical: A to Z</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Main Product Grid */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-4">
        {error && (
          <Alert severity="error" className="mb-6">
            {error}
          </Alert>
        )}

        {loading ? (
          <div className="min-h-[400px] flex flex-col items-center justify-center gap-3">
            <CircularProgress size={26} sx={{ color: "#111827" }} />
            <span className="text-[11px] uppercase tracking-widest text-gray-400 font-medium">
              Updating catalog collection...
            </span>
          </div>
        ) : products.length === 0 ? (
          <div className="min-h-[350px] bg-white rounded-xl border border-gray-200/80 p-8 flex flex-col items-center justify-center text-center max-w-lg mx-auto my-8">
            <span className="w-10 h-10 rounded-full bg-gray-100 flex items-center justify-center text-gray-400 mb-3">
              <SearchOutlinedIcon sx={{ fontSize: 20 }} />
            </span>
            <h3 className="text-base font-semibold text-gray-900 mb-1">No products found</h3>
            <p className="text-xs text-gray-500 max-w-sm mb-4 leading-relaxed">
              We couldn't find any products matching your current filters. Try searching with different keywords or reset category filters.
            </p>
            <button
              type="button"
              onClick={() => {
                setSelectedCategory("All");
                setSearchQuery("");
                setSortBy("default");
              }}
              className="px-4 py-2 bg-stone-950 text-white rounded-lg text-xs font-semibold uppercase tracking-wider hover:bg-stone-800 transition-colors"
            >
              Reset All Filters
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4 sm:gap-6">
            {products.map((prod) => (
              <ProductCard key={prod.id} product={prod} />
            ))}
          </div>
        )}

        {/* Bottom Pagination */}
        {!loading && totalCount > pageSize && (
          <div className="mt-12 flex justify-center">
            <Pagination
              count={totalPages}
              page={page}
              onChange={handlePageChange}
              shape="rounded"
              sx={{
                "& .MuiPaginationItem-root": {
                  fontSize: "12px",
                  borderRadius: "8px",
                },
                "& .Mui-selected": {
                  backgroundColor: "#0c0a09 !important",
                  color: "#ffffff !important",
                },
              }}
            />
          </div>
        )}
      </main>
    </div>
  );
}
