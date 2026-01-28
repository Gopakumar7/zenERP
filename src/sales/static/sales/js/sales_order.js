/* src/sales/static/sales/js/sales_order.js */
document.addEventListener("DOMContentLoaded", function () {
    console.log("Sales Order Logic Loaded (Vanilla JS)");

    // --- Calculation Logic ---
    function updateTotals() {
        let totalAmount = 0.0;
        const rows = document.querySelectorAll('tr.form-row');

        rows.forEach(row => {
            // Skip empty templates or deleted rows
            if (row.id && row.id.endsWith('-empty')) return;
            if (row.classList.contains('deleted_row')) return;

            // Check for Delete Checkbox (id ends with -DELETE)
            const deleteInput = row.querySelector('input[id$="-DELETE"]');
            if (deleteInput && deleteInput.checked) return;

            // Selectors for Django Admin
            const qtyInput = row.querySelector('input[id$="-quantity"]');
            const priceInput = row.querySelector('input[id$="-price_unit"]');

            // Subtotal Selector Strategy:
            // 1. TabularInline Readonly: <td class="field-subtotal"><p>...</p></td>
            // 2. StackedInline Readonly: <div class="field-subtotal"><div class="readonly">...</div></div>
            let subtotalField = row.querySelector('.field-subtotal p');
            if (!subtotalField) {
                subtotalField = row.querySelector('.field-subtotal .readonly');
            }

            if (qtyInput && priceInput) {
                const qty = parseFloat(qtyInput.value) || 0;
                const price = parseFloat(priceInput.value) || 0;
                const subtotal = qty * price;

                if (subtotalField) {
                    subtotalField.textContent = subtotal.toFixed(2);
                }
                totalAmount += subtotal;
            }
        });

        // Update Grand Total
        const totalField = document.querySelector('.field-amount_total .readonly');
        if (totalField) {
            totalField.textContent = totalAmount.toFixed(2);
        }
    }

    // --- Fetch Logic ---
    function fetchProductDetails(selectElement) {
        const productId = selectElement.value;
        if (!productId) return;

        // Extract ID prefix (e.g. id_lines-0) from id_lines-0-product
        const idParts = selectElement.id.split('-');
        // Remove known suffix if exists
        const prefix = selectElement.id.replace('-product', '');

        // Find sibling elements manually to be safe
        const priceInput = document.getElementById(prefix + '-price_unit');
        const uomSelect = document.getElementById(prefix + '-uom');

        console.log(`Fetching for Product ${productId} on row ${prefix}`);

        // Construct Query: Product ID + current UoM (if selected)
        let url = `/sales/product_details/${productId}/`;
        if (uomSelect && uomSelect.value) {
            url += `?uom_id=${uomSelect.value}`;
        }

        fetch(url)
            .then(response => response.json())
            .then(data => {
                console.log("Data:", data);

                // Update Price
                if (priceInput) {
                    priceInput.value = data.price;
                    // Trigger input event manually so listeners know it changed
                    priceInput.dispatchEvent(new Event('input', { bubbles: true }));
                }

                // Update UoM (Auto-select if not set)
                if (uomSelect && data.uom_id && !uomSelect.value) {
                    uomSelect.value = data.uom_id;
                    uomSelect.dispatchEvent(new Event('change', { bubbles: true }));
                }

                updateTotals();
            })
            .catch(err => console.error("Fetch Error:", err));
    }

    // --- Global Event Delegation ---
    // We listen on 'document' to catch events from dynamic rows added later

    // 1. Input Change (Qty/Price)
    document.addEventListener('input', function (e) {
        if (e.target.matches('input[id$="-quantity"]') || e.target.matches('input[id$="-price_unit"]')) {
            updateTotals();
        }
    });

    // 2. Product/UoM Change
    // Django Admin uses Select2, which hides the real select and uses its own events.
    // However, it usually triggers a 'change' on the underlying hidden select.
    // If native change doesn't fire, we might need a MutationObserver, but try this first.
    // 4. Delete Checkbox (For Saved Rows)
    document.addEventListener('change', function (e) {
        if (e.target.matches('input[id$="-DELETE"]')) {
            console.log("Delete checkbox changed");
            updateTotals();
        }
        // Also catch product/uom changes here
        if (e.target.matches('select[id$="-product"]') || e.target.matches('select[id$="-uom"]')) {
            fetchProductDetails(e.target.closest('tr').querySelector('select[id$="-product"]'));
        }
    });

    // 5. Remove Button (For New Dynamic Rows)
    // Django removes the row from DOM, so we need to wait a moment or listen for click
    document.addEventListener('click', function (e) {
        if (e.target.matches('.inline-deletelink')) {
            console.log("Remove button clicked");
            // Wait for Django to remove the row from DOM
            setTimeout(updateTotals, 200);
        }
    });

    // 6. Add Row Button (To update totals if needed, though usually empty)
    document.addEventListener('click', function (e) {
        if (e.target.matches('.add-row a')) {
            setTimeout(updateTotals, 200);
        }
    });

    // 3. JQUERY FALLBACK FOR SELECT2
    // Django Admin Select2 events are tricky. We hook into jQuery specifically for the change event
    if (typeof django !== 'undefined' && django.jQuery) {
        django.jQuery(document).on('change', 'select[id$="-product"], select[id$="-uom"]', function () {
            // Find the raw DOM element and re-use our logic
            // The 'this' here is the Select element
            const row = this.closest('tr');
            const productSelect = row.querySelector('select[id$="-product"]');
            if (productSelect) fetchProductDetails(productSelect);
        });
    }

    // Initial Calc
    setTimeout(updateTotals, 500);
});
