import { apiClient } from "./client";

export interface ProductSizeInfo {
  size: string;
  stock_quantity: number;
  size_id?: number;
}

export interface BackendProduct {
  id: number;
  slug: string;
  product_name: string;
  product_type?: string;
  price: number;
  sale_price?: number | null;
  blurb?: string | null;
  description?: string | null;
  image_url?: string | null;
  sizes?: ProductSizeInfo[];
  specifications?: Record<string, any> | null;
}

export interface GetProductsParams {
  page?: number;
  limit?: number;
}

export interface SearchProductsParams {
  q?: string;
  category?: string;
  brand?: string;
  min_price?: number;
  max_price?: number;
  in_stock?: boolean;
  on_sale_only?: boolean;
  sort_by?: string;
  page?: number;
  limit?: number;
}

export interface SearchProductsResponse {
  total: number;
  page: number;
  limit: number;
  items: BackendProduct[];
}

export const productApi = {
  /**
   * Fetch paginated list of products from backend PostgreSQL catalog.
   */
  async getProducts({ page = 0, limit = 10 }: GetProductsParams = {}): Promise<BackendProduct[]> {
    return apiClient<BackendProduct[]>(`/products?page=${page}&limit=${limit}`);
  },

  /**
   * Multi-filter search across PostgreSQL catalog with pagination & total count.
   */
  async searchProducts(params: SearchProductsParams = {}): Promise<SearchProductsResponse> {
    const queryParams = new URLSearchParams();
    if (params.q && params.q.trim()) queryParams.append("q", params.q.trim());
    if (params.category && params.category !== "All") queryParams.append("category", params.category);
    if (params.brand) queryParams.append("brand", params.brand);
    if (params.min_price !== undefined) queryParams.append("min_price", params.min_price.toString());
    if (params.max_price !== undefined) queryParams.append("max_price", params.max_price.toString());
    if (params.in_stock !== undefined) queryParams.append("in_stock", params.in_stock.toString());
    if (params.on_sale_only) queryParams.append("on_sale_only", "true");
    if (params.sort_by && params.sort_by !== "default") queryParams.append("sort_by", params.sort_by);
    if (params.page !== undefined) queryParams.append("page", params.page.toString());
    if (params.limit !== undefined) queryParams.append("limit", params.limit.toString());

    const queryString = queryParams.toString();
    const endpoint = queryString ? `/products/search?${queryString}` : `/products/search`;
    return apiClient<SearchProductsResponse>(endpoint);
  },

  /**
   * Fetch single product detail by slug.
   */
  async getProductBySlug(slug: string): Promise<BackendProduct> {
    return apiClient<BackendProduct>(`/products/${slug}`);
  },
};
