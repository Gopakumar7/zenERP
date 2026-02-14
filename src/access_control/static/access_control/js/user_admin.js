/* src/access_control/static/access_control/js/user_admin.js */
document.addEventListener('DOMContentLoaded', function () {
    const groupSelect = document.querySelector('#id_groups');

    // Only run if the group select and permission widget exist
    if (!groupSelect) return;

    groupSelect.addEventListener('change', function () {
        const groupId = this.value;
        if (!groupId) return;

        // Fetch permissions for the selected group
        fetch(`/access-control/api/group-permissions/${groupId}/`)
            .then(response => response.json())
            .then(data => {
                const permIds = data.permissions; // Array of permission IDs

                // The FilteredSelectMultiple widget uses two select boxes:
                // #id_user_permissions_from (Available)
                // #id_user_permissions_to (Chosen)
                // We need to select the items in '_from' and move them to '_to'.

                const fromBox = document.querySelector('#id_user_permissions_from');
                const toBox = document.querySelector('#id_user_permissions_to');

                if (!fromBox || !toBox) return;

                // 1. Identify options in 'from' box that match the group permissions
                const optionsToMove = [];
                for (let option of fromBox.options) {
                    if (permIds.includes(parseInt(option.value))) {
                        optionsToMove.push(option);
                    }
                }

                // 2. Select them programmatically
                // Note: SelectBox.js might be managing this, but modifying DOM usually works if we trigger the move event.
                // Alternatively, we can just append them to 'toBox' and remove from 'fromBox'.
                // But simply calling the global SelectBox.move() is safer if available.

                if (window.SelectBox) {
                    // SelectBox.move expects IDs of the boxes
                    // But first we must mark options as selected
                    optionsToMove.forEach(opt => opt.selected = true);
                    window.SelectBox.move('id_user_permissions_from', 'id_user_permissions_to');

                    // Unselect them in the destination so user can continue working
                    // (SelectBox usually leaves them selected)
                    for (let option of toBox.options) {
                        option.selected = false;
                    }
                } else {
                    // Fallback: Manually move (simple DOM manipulation)
                    optionsToMove.forEach(opt => {
                        toBox.appendChild(opt);
                        opt.selected = true; // Typically 'to' box implies selection
                    });
                }
            })
            .catch(error => console.error('Error fetching permissions:', error));
    });
});
