## Content Grid
```html
<!-- 1-col mobile → 2-col tablet → 2-col desktop -->
<div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-2 gap-4 sm:gap-6">
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 1</div>
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 2</div>
  <div class="bg-white rounded-lg p-4 shadow-sm">Item 3</div>
  <!-- More items... -->
</div>
```

## Footer
```html
<footer class="bg-gray-900 text-gray-300">
  <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 lg:py-12">
    <!-- Logo + description -->
    <div class="mb-8">
      <a href="/" class="text-xl font-bold text-white">Logo</a>
      <p class="mt-2 text-sm text-gray-400 max-w-md">Description</p>
    </div>

    <!-- 1-col mobile → 2-col tablet → 3-col desktop -->
    <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-8">
      <nav>
        <h3 class="text-sm font-semibold text-white mb-3">Section 1</h3>
        <ul class="space-y-2 text-sm">
          <li><a href="#" class="hover:text-white transition">Link 1</a></li>
          <li><a href="#" class="hover:text-white transition">Link 2</a></li>
        </ul>
      </nav>
      <!-- More sections... -->
    </div>
  </div>
</footer>
```

## Responsive Utilities
```css
/* Hide on mobile, show on desktop */
.hidden lg:block

/* Show on mobile, hide on desktop */
lg:hidden

/* Responsive padding */
px-4 sm:px-6 lg:px-8

/* Responsive text */
text-2xl sm:text-3xl lg:text-4xl

/* Responsive gap */
gap-4 sm:gap-6 lg:gap-8

/* Responsive grid */
grid-cols-1 sm:grid-cols-2 lg:grid-cols-3

/* Touch-friendly mobile targets */
min-h-[44px] min-w-[44px]
```