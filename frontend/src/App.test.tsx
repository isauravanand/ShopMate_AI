import React from 'react';
import { render, screen } from '@testing-library/react';
import App from './App';

test('renders ShopMate storefront and concierge assistant', () => {
  render(<App />);
  const brandElements = screen.getAllByText(/SHOPMATE/i);
  expect(brandElements.length).toBeGreaterThan(0);
  expect(screen.getByText(/Concierge/i)).toBeInTheDocument();
});
