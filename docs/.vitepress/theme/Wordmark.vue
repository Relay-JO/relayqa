<!-- The product's name drawn as the tool draws it (web/src/components/Wordmark.tsx): the first part plain, the second in
     the accent, from the product's one source. -->
<script setup lang="ts">
import product from "../../../web/src/lib/product.json";
</script>

<template>
  <span class="wordmark" dir="ltr">{{ product.first }}<span>{{ product.second }}</span></span>
</template>
