/* Purchase Admin Enhancements (v2 - UI Sync & Alignment) */

(function ($) {
    const jq = (window.django && window.django.jQuery) || window.jQuery || $;
    if (!jq) return;

    const currencySymbol = (window.MINDZEN_CONFIG && window.MINDZEN_CONFIG.currencySymbol) || '$';

    jq(document).ready(function () {
        scanAndRepair();
        setInterval(scanAndRepair, 500);

        const observer = new MutationObserver(scanAndRepair);
        const inlineWrapper = document.querySelector('.inline-group');
        if (inlineWrapper) observer.observe(inlineWrapper, { childList: true, subtree: true, attributes: true });

        jq(document).on('formset:added', scanAndRepair);

        // --- Vendor Auto-Fill ---
        const vendorSelect = jq('#id_vendor');
        function fetchVendorDetails(vendorId) {
            if (!vendorId) return;
            let infoBox = jq('#vendor-info-box');
            if (!infoBox.length) {
                vendorSelect.closest('.form-row').append('<div id="vendor-info-box" style="margin-left: 170px; margin-top: 5px; color: #666; font-size: 0.9em;"></div>');
                infoBox = jq('#vendor-info-box');
            }
            fetch(`/purchase/api/vendor_details/${vendorId}/`).then(r => r.json()).then(data => {
                infoBox.html(`<strong>Phone:</strong> ${data.phone || 'N/A'} <br><strong>Address:</strong> ${data.address || 'N/A'}`);
            });
        }
        vendorSelect.on('change', function () { fetchVendorDetails(this.value); });
        if (vendorSelect.val()) fetchVendorDetails(vendorSelect.val());
    });

    function scanAndRepair() {
        // Move Error Messages to New Row
        jq('.errorlist').not('.moved').each(function () {
            var $errorList = jq(this);
            var $td = $errorList.closest('td');
            var $tr = $td.closest('tr');
            if ($tr.hasClass('error-row')) return;
            if ($tr.next('.error-row').length === 0) {
                $tr.after('<tr class="error-row"><td colspan="100%" style="border-top: none; padding: 0 8px 8px 8px;"></td></tr>');
            }
            var $errorRow = $tr.next('.error-row').find('td');
            $errorList.addClass('moved').appendTo($errorRow);
        });
        jq('.form-row').not('.empty-form').each(function () {
            repairRow(jq(this));
        });
        addCurrencyPrefix();
    }

    function repairRow($row) {
        if (!$row.length || $row.hasClass('empty-form')) return;

        // 1. REPAIR SELECT2 (Auto-width and Sync)
        if (jq.fn.djangoAdminSelect2) {
            $row.find('.admin-autocomplete').each(function () {
                const $el = jq(this);
                const $container = $el.next('.select2-container');
                const isNarrow = $container.length && ($container.width() < 100);
                if (isNarrow) {
                    $el.select2('destroy');
                    $el.djangoAdminSelect2({ width: '100%' });
                }
            });
        }

        // 2. PRECISION TWO-STORY STACK
        $row.find('.field-product').each(function () {
            const $cell = jq(this);
            if ($cell.find('.v83-icon-bar').length === 0) {
                if ($cell.find('.v83-input-box').length === 0) {
                    const $children = $cell.contents().filter(function () {
                        return this.nodeType === 1 || (this.nodeType === 3 && jq.trim(this.textContent) !== "");
                    });
                    $cell.prepend('<div class="v83-input-box"></div>');
                    $cell.find('.v83-input-box').append($children);
                }
                $cell.append('<div class="v83-icon-bar"></div>');
                const $bar = $cell.find('.v83-icon-bar');
                const $djangoIcons = $cell.find('.related-widget-wrapper-link');
                $djangoIcons.each(function () {
                    const $link = jq(this);
                    if ($link.hasClass('add-related')) $link.html('<i class="fas fa-plus" style="color: #8bc34a; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('change-related')) $link.html('<i class="fas fa-pencil-alt" style="color: #b0b0b0; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('delete-related')) $link.html('<i class="fas fa-trash" style="color: #e57373; font-size: 0.9em; opacity: 0.8;"></i>');
                    else if ($link.hasClass('view-related')) $link.html('<i class="fas fa-eye" style="color: #b0b0b0; font-size: 0.9em; opacity: 0.8;"></i>');

                    // Re-bind the click event manually since moving the element strips Django's delegation in some versions
                    $link.on('click', function (e) {
                        e.preventDefault();
                        if (window.showRelatedObjectPopup) {
                            window.showRelatedObjectPopup(this);
                        } else {
                            window.open(this.href, '_blank', 'width=800,height=600,resizable=yes,scrollbars=yes');
                        }
                    });
                });
                if ($djangoIcons.length) $bar.append($djangoIcons);

                $bar.append(`<span class="v83-icon-btn stock-icon" title="Check Stock"><i class="fas fa-boxes" style="font-size: 0.9em; opacity: 0.8;"></i></span>`);
                updateIcons($row);
            }
        });

        if ($row[0].dataset.v83Done === "true") { $row[0].removeAttribute('data-v83-done'); }
        if (!$row[0].dataset.v84Done) {
            const qtyInput = $row.find('input[name*="-quantity"]');
            if (qtyInput.val() === "1.0") {
                $row.find('.field-price_total p, .field-subtotal p').text('0.00 ' + currencySymbol);
            }
            $row[0].dataset.v84Done = "true";
        }
    }

    // --- Interaction ---
    jq(document).on('change select2:select', 'select[name*="product"]', function () {
        handleProductChange(jq(this).closest('.form-row'), jq(this).val());
    });

    jq(document).on('change select2:select', 'select[name*="uom"]', function () {
        fetchPrice(jq(this).closest('.form-row'));
    });

    jq(document).on('input change', 'input[name*="quantity"], input[name*="price_unit"]', function () {
        if (jq(this).is(':focus')) calculateRowTotal(jq(this).closest('.form-row'));
    });

    jq(document).on('change', 'input[name*="subtotal"], input[name*="price_total"]', function () {
        calculateReverseFromTotal(jq(this).closest('.form-row'), jq(this));
    });

    jq(document).on('click', '.stock-icon', function () {
        const data = jq(this).data('stock-data');
        if (data && window.showMindzenModal) window.showMindzenModal('Stock Check: ' + data.name, `Available: ${data.available}\nNet: ${data.net}\n\nLocations:\n${data.locations.map(l => `- ${l.location__name}: ${l.quantity}`).join('\n')}`);
    });

    // --- Implementation ---
    function handleProductChange($row, pid) {
        if (!pid) { updateIcons($row); return; }
        // Use purchase API to get Cost and UoMs
        fetch(`/purchase/api/product_cost/${pid}/`).then(r => r.json()).then(data => {
            const uom = $row.find('select[name*="uom"]');
            if (uom.length) {
                uom.empty().append(new Option('---------', ''));
                if (data.valid_uoms) data.valid_uoms.forEach(u => uom.append(new Option(u.name, u.id)));
                if (data.uom_id) uom.val(data.uom_id);
            }

            // Set price directly and recalculate to save a second network call
            $row.find('input[name*="price_unit"]').val(data.cost);
            calculateRowTotal($row);

            updateIcons($row);
        });
    }

    function calculateRowTotal($row) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 0;
        const prc = parseFloat($row.find('input[name*="-price_unit"]').val()) || 0;
        let sub = (qty * prc);

        const $subInput = $row.find('input[name*="subtotal"], input[name*="price_total"]');
        const $subText = $row.find('.field-subtotal p, .field-price_total p, .field-subtotal .readonly, .field-price_total .readonly');

        if ($subInput.length && !$subInput.is(':focus')) $subInput.val(sub.toFixed(2));
        $subText.text(sub.toFixed(2) + ' ' + currencySymbol);

        updateGrandTotal();
    }

    function calculateReverseFromTotal($row, $changedInput) {
        const qty = parseFloat($row.find('input[name*="-quantity"]').val()) || 1;
        if (qty === 0) return;
        const val = parseFloat($changedInput.val()) || 0;
        const newPrc = val / qty;
        $row.find('input[name*="-price_unit"]').val(newPrc.toFixed(2));
        calculateRowTotal($row);
    }

    function updateGrandTotal() {
        let total = 0;
        jq('.form-row').not('.empty-form').each(function () {
            const qty = parseFloat(jq(this).find('input[name*="-quantity"]').val()) || 0;
            const prc = parseFloat(jq(this).find('input[name*="-price_unit"]').val()) || 0;
            total += (qty * prc);
        });
        const target = jq('#id_amount_total, .field-amount_total .readonly');
        if (target.length) {
            const displayStr = total.toFixed(2) + ' ' + currencySymbol;
            if (target.is('input')) target.val(total.toFixed(2));
            else target.text(displayStr);
        }
    }

    function fetchPrice($row) {
        const p = $row.find('select[name*="product"]').val(), u = $row.find('select[name*="uom"]').val();
        if (p && u) fetch(`/purchase/api/product_cost/${p}/?uom_id=${u}`).then(r => r.json()).then(d => {
            $row.find('input[name*="price_unit"]').val(d.cost);
            calculateRowTotal($row);
        });
    }

    function updateIcons($row) {
        const pid = $row.find('select[name*="product"]').val(), s = $row.find('.stock-icon');
        const $change = $row.find('.change-related');
        const $view = $row.find('.view-related');

        if (!pid) {
            s.css('color', '#ccc');
            $change.css({ 'pointer-events': 'none' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0', 'opacity': '0.5' });
            $view.css({ 'pointer-events': 'none' }).removeAttr('href').find('i').css({ 'color': '#b0b0b0', 'opacity': '0.5' });
            return;
        } else {
            // Reconstruct Django Admin URL dynamically for selected product
            const changeUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;
            const viewUrl = `/admin/inventory/product/${pid}/change/?_popup=1`;

            $change.attr('href', changeUrl).css({ 'pointer-events': 'auto' }).find('i').css({ 'color': '#ffc107', 'opacity': '1' });
            $view.attr('href', viewUrl).css({ 'pointer-events': 'auto' }).find('i').css({ 'color': '#17a2b8', 'opacity': '1' });
        }

        // Use the sales stock_check API as it just queries inventory
        fetch(`/sales/api/stock_check/${pid}/`).then(r => r.json()).then(data => {
            const qty = parseFloat(data.net);
            let c = '#adb5bd';
            if (qty > 0) {
                const f = Math.min(qty, 50) / 50;
                c = `hsl(120, ${60 + (40 * f)}%, ${45 - (20 * f)}%)`;
            } else if (qty < 0) {
                const f = Math.min(Math.abs(qty), 20) / 20;
                c = `hsl(0, ${70 + (30 * f)}%, ${55 - (25 * f)}%)`;
            }
            s.css('color', c).data('stock-data', data);
        }).catch(e => console.log('Stock API not available yet', e));
    }

    function addCurrencyPrefix() {
        jq('input[name*="price_unit"], input[name*="subtotal"], input[name*="price_total"], #id_amount_total').each(function () {
            if (this.dataset.v84Processed || this.type === 'hidden') return;
            this.dataset.v84Processed = "true";
            const $input = jq(this);
            if (!$input.parent().hasClass('price-field-wrapper')) {
                $input.wrap('<div class="price-field-wrapper"></div>');
                $input.before(`<span class="currency-label">${currencySymbol}</span>`);
            }
        });
    }

    // Modal polyfill
    if (!window.showMindzenModal) {
        window.showMindzenModal = function (title, bodyText) {
            alert(title + '\\n\\n' + bodyText);
        };
    }

})(window.django ? window.django.jQuery : window.jQuery);
