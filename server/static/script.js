// Global variables
let authToken = localStorage.getItem('authToken') || sessionStorage.getItem('authToken') || null;
let currentUser = localStorage.getItem('currentUser') || sessionStorage.getItem('currentUser') ? 
    JSON.parse(localStorage.getItem('currentUser') || sessionStorage.getItem('currentUser')) : null;

// Authentication Functions
async function handleLogin(event) {
    event.preventDefault();
    
    const username = document.getElementById('login-username').value;
    const password = document.getElementById('login-password').value;
    const rememberMe = document.getElementById('login-remember').checked;
    const errorElement = document.getElementById('login-error');
    
    errorElement.textContent = '';
    
    try {
        console.log('Attempting login for:', username);
        
        const response = await fetch('/api/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ username, password })
        });
        
        const data = await response.json();
        
        if (data.status === 'success') {
            authToken = data.token;
            currentUser = data.user;
            
            // Storage selection based on Remember Me
            const storage = rememberMe ? localStorage : sessionStorage;
            
            storage.setItem('authToken', authToken);
            storage.setItem('currentUser', JSON.stringify(currentUser));
            
            // Also store username for pre-filling if Remember Me is checked
            if (rememberMe) {
                localStorage.setItem('rememberedUsername', username);
            } else {
                localStorage.removeItem('rememberedUsername');
            }
            
            updateUserInfo();
            hideLoginOverlay();
            showToast('Login successful!', 'success');
            loadDashboardData();
        } else {
            errorElement.textContent = data.message || 'Login failed';
        }
    } catch (error) {
        console.error('Login error:', error);
        errorElement.textContent = 'Login failed. Please try again.';
    }
}

function logout() {
    authToken = null;
    currentUser = null;
    
    // Clear both storages
    localStorage.removeItem('authToken');
    localStorage.removeItem('currentUser');
    sessionStorage.removeItem('authToken');
    sessionStorage.removeItem('currentUser');
    
    showLoginOverlay();
    showToast('Logged out successfully', 'info');
}

function updateUserInfo() {
    const userInfo = document.getElementById('user-info');
    if (currentUser && userInfo) {
        userInfo.innerHTML = `
            <div class="user-avatar">
                <i class="fas fa-user"></i>
            </div>
            <div class="user-details">
                <div class="user-name">${currentUser.first_name || currentUser.username}</div>
                <div class="user-role">
                    <span class="role-badge ${currentUser.role.toLowerCase()}">${currentUser.role}</span>
                </div>
            </div>
        `;
    }
}

function hideLoginOverlay() {
    document.getElementById('login-overlay').style.display = 'none';
    document.getElementById('login-overlay').classList.add('hidden');
}

function showLoginOverlay() {
    document.getElementById('login-overlay').style.display = 'flex';
    document.getElementById('login-overlay').classList.remove('hidden');
    
    // Pre-fill username if remembered
    const rememberedUsername = localStorage.getItem('rememberedUsername');
    if (rememberedUsername) {
        document.getElementById('login-username').value = rememberedUsername;
        document.getElementById('login-remember').checked = true;
        // Focus password field if username is pre-filled
        document.getElementById('login-password').focus();
    }
}

function checkAuth() {
    // Check both storages
    const storedToken = localStorage.getItem('authToken') || sessionStorage.getItem('authToken');
    const storedUser = localStorage.getItem('currentUser') || sessionStorage.getItem('currentUser');
    
    if (storedToken && storedUser) {
        authToken = storedToken;
        currentUser = JSON.parse(storedUser);
        
        updateUserInfo();
        applyRoleRestrictions();
        hideLoginOverlay();
        loadDashboardData();
    } else {
        showLoginOverlay();
    }
}

// API Helper Functions
function getAuthHeaders() {
    return {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${authToken}`
    };
}

async function makeAuthenticatedRequest(url, options = {}) {
    const headers = authToken ? { 'Authorization': `Bearer ${authToken}`, 'Content-Type': 'application/json' } : { 'Content-Type': 'application/json' };
    const mergedOptions = {
        headers: headers,
        ...options
    };
    
    const response = await fetch(url, mergedOptions);
    
    if (response.status === 401 && authToken) {
        logout();
        return null;
    }
    
    return response;
}

// User Management Functions
async function loadUsers() {
    const response = await makeAuthenticatedRequest('/api/users');
    if (response && response.ok) {
        const users = await response.json();
        displayUsers(users);
    }
}

function displayUsers(users) {
    const tbody = document.getElementById('users-table-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    users.forEach(user => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${user.username}</td>
            <td>${user.first_name || '-'} ${user.last_name || '-'}</td>
            <td>${user.email || '-'}</td>
            <td><span class="role-badge ${user.role.toLowerCase()}">${user.role}</span></td>
            <td>${user.status}</td>
            <td>
                <button class="btn-sm btn-primary" onclick="editUser(${user.id})">Edit</button>
                <button class="btn-sm btn-danger" onclick="deleteUser(${user.id})">Delete</button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

async function registerNewUser() {
    const form = document.getElementById('user-registration-form');
    const formData = new FormData(form);
    
    const userData = {
        username: formData.get('username'),
        password: formData.get('password'),
        email: formData.get('email'),
        role: formData.get('role'),
        first_name: formData.get('first_name'),
        last_name: formData.get('last_name'),
        phone: formData.get('phone'),
        rfid_uid: formData.get('rfid_uid')
    };
    
    try {
        const response = await makeAuthenticatedRequest('/api/users/register', {
            method: 'POST',
            body: JSON.stringify(userData)
        });
        
        if (response && response.ok) {
            const data = await response.json();
            if (data.status === 'success') {
                showToast('User registered successfully!', 'success');
                closeModal('user-modal');
                loadUsers();
                form.reset();
            } else {
                showToast(data.message || 'Failed to register user', 'error');
            }
        }
    } catch (error) {
        console.error('Registration error:', error);
        showToast('Failed to register user', 'error');
    }
}

// Profile Management Functions
async function loadProfile() {
    const response = await makeAuthenticatedRequest('/api/profile');
    if (response && response.ok) {
        const profile = await response.json();
        displayProfile(profile);
    }
}

function displayProfile(profile) {
    const profileForm = document.getElementById('profile-form');
    if (profileForm) {
        profileForm.username.value = profile.username || '';
        profileForm.email.value = profile.email || '';
        profileForm.first_name.value = profile.first_name || '';
        profileForm.last_name.value = profile.last_name || '';
        profileForm.phone.value = profile.phone || '';
    }
    
    const profilePhoto = document.getElementById('profile-photo-img');
    if (profilePhoto && profile.profile_photo) {
        profilePhoto.src = profile.profile_photo;
    }
    
    const attendanceDisplay = document.getElementById('attendance-percentage');
    if (attendanceDisplay && profile.attendance_percentage !== undefined) {
        attendanceDisplay.textContent = `${profile.attendance_percentage}%`;
    }
}

async function updateProfile() {
    const form = document.getElementById('profile-form');
    const formData = new FormData(form);
    
    const profileData = {
        email: formData.get('email'),
        first_name: formData.get('first_name'),
        last_name: formData.get('last_name'),
        phone: formData.get('phone')
    };
    
    try {
        const response = await makeAuthenticatedRequest('/api/profile/update', {
            method: 'POST',
            body: JSON.stringify(profileData)
        });
        
        if (response && response.ok) {
            const data = await response.json();
            if (data.status === 'success') {
                showToast('Profile updated successfully!', 'success');
                loadProfile();
            } else {
                showToast(data.message, 'error');
            }
        }
    } catch (error) {
        console.error('Profile update error:', error);
        showToast('Failed to update profile', 'error');
    }
}

async function uploadProfilePhoto() {
    const fileInput = document.getElementById('profile-photo-input');
    const file = fileInput.files[0];
    
    if (!file) {
        showToast('Please select a photo', 'error');
        return;
    }
    
    const formData = new FormData();
    formData.append('photo', file);
    
    const response = await fetch('/api/profile/upload-photo', {
        method: 'POST',
        headers: authToken ? { 'Authorization': `Bearer ${authToken}` } : {},
        body: formData
    });
    
    if (response.ok) {
        const data = await response.json();
        if (data.status === 'success') {
            showToast('Photo uploaded successfully!', 'success');
            document.getElementById('profile-photo-img').src = data.photo_url;
            fileInput.value = '';
        } else {
            showToast(data.message, 'error');
        }
    }
}

// Bulk CSV Upload
async function uploadCSV() {
    const fileInput = document.getElementById('csv-file-input');
    const file = fileInput.files[0];
    
    if (!file) {
        showToast('Please select a CSV file', 'error');
        return;
    }
    
    const formData = new FormData();
    formData.append('csv_file', file);
    
    const response = await fetch('/api/students/bulk-upload', {
        method: 'POST',
        headers: authToken ? { 'Authorization': `Bearer ${authToken}` } : {},
        body: formData
    });
    
    if (response.ok) {
        const data = await response.json();
        if (data.status === 'success') {
            showToast(`${data.message}`, 'success');
            if (data.errors.length > 0) {
                console.log('Upload errors:', data.errors);
            }
            loadStudents();
            fileInput.value = '';
        } else {
            showToast(data.message, 'error');
        }
    }
}

// Load Attendance Sheet
let allAttendanceData = [];
let filteredAttendanceData = [];
let currentPage = 1;
let recordsPerPage = 25;
let sortColumn = 'scan_date';
let sortDirection = 'desc';

async function loadAttendanceSheet() {
    console.log('Loading attendance sheet...');
    showLoading(true);
    try {
        // Use regular fetch since we removed JWT for testing
        const response = await fetch('/api/attendance');
        console.log('Attendance response:', response);
        
        if (response && response.ok) {
            const attendance = await response.json();
            console.log('Attendance data:', attendance);
            
            allAttendanceData = attendance || [];
            filteredAttendanceData = [...allAttendanceData];
            
            console.log('Total attendance records:', allAttendanceData.length);
            displayAttendanceSheet();
            updateStatistics();
        } else {
            console.log('Failed to load attendance - response not ok');
            showEmptyState(true);
        }
    } catch (error) {
        console.error('Failed to load attendance sheet:', error);
        showEmptyState(true);
    } finally {
        showLoading(false);
    }
}

function displayAttendanceSheet() {
    const tbody = document.getElementById('attendance-sheet-body');
    if (!tbody) {
        console.error('Attendance sheet body not found!');
        return;
    }
    
    console.log('Displaying attendance, total records:', filteredAttendanceData.length);
    
    if (filteredAttendanceData.length === 0) {
        console.log('No attendance data to display');
        showEmptyState(true);
        return;
    }
    
    showEmptyState(false);
    
    // Calculate pagination
    const startIndex = (currentPage - 1) * recordsPerPage;
    const endIndex = startIndex + recordsPerPage;
    const pageData = filteredAttendanceData.slice(startIndex, endIndex);
    
    console.log('Page data:', pageData);
    
    tbody.innerHTML = '';
    
    pageData.forEach((record, index) => {
        console.log('Processing attendance record:', record);
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${record.name || 'N/A'}</td>
            <td><span class="dept-badge">${record.department || 'N/A'}</span> <span class="year-badge">${record.year || ''}</span></td>
            <td>${record.roll_number || 'N/A'}</td>
            <td>${record.subject || 'N/A'}</td>
            <td>${formatDate(record.scan_date)}</td>
            <td>${record.scan_time || 'N/A'}</td>
            <td>${record.scan_time_out || '-'}</td>
            <td><span class="status-badge ${record.status?.toLowerCase() || 'present'}">${record.status || 'Present'}</span></td>
            <td>
                <div class="action-buttons">
                    <button class="btn-action btn-edit" onclick="editAttendanceRecord(${record.id})" title="Edit">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn-action btn-delete" onclick="deleteAttendanceRecord(${record.id})" title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </td>
        `;
        tbody.appendChild(row);
        console.log('Added row for:', record.name);
    });
    
    console.log('Total rows added:', tbody.children.length);
    updatePagination();
}

function updateStatistics() {
    const totalRecords = filteredAttendanceData.length;
    const presentCount = filteredAttendanceData.filter(r => r.status && r.status.toLowerCase() === 'present').length;
    const lateCount = filteredAttendanceData.filter(r => r.status && r.status.toLowerCase() === 'late').length;
    const absentCount = filteredAttendanceData.filter(r => r.status && r.status.toLowerCase() === 'absent').length;
    const attendancePercentage = totalRecords > 0 ? ((presentCount / totalRecords) * 100).toFixed(1) : 0;
    
    const totalEl = document.getElementById('total-records');
    const presentEl = document.getElementById('present-count');
    const lateEl = document.getElementById('late-count');
    const absentEl = document.getElementById('absent-count');
    const pctEl = document.getElementById('attendance-percentage');
    
    if (totalEl) totalEl.textContent = totalRecords;
    if (presentEl) presentEl.textContent = presentCount;
    if (lateEl) lateEl.textContent = lateCount;
    if (absentEl) absentEl.textContent = absentCount;
    if (pctEl) pctEl.textContent = `${attendancePercentage}%`;
}

function updatePagination() {
    const totalPages = Math.ceil(filteredAttendanceData.length / recordsPerPage);
    const pageInfo = document.getElementById('page-info');
    const prevBtn = document.getElementById('prev-btn');
    const nextBtn = document.getElementById('next-btn');
    
    pageInfo.textContent = `Page ${currentPage} of ${totalPages}`;
    prevBtn.disabled = currentPage === 1;
    nextBtn.disabled = currentPage === totalPages || totalPages === 0;
}

function previousPage() {
    if (currentPage > 1) {
        currentPage--;
        displayAttendanceSheet();
    }
}

function nextPage() {
    const totalPages = Math.ceil(filteredAttendanceData.length / recordsPerPage);
    if (currentPage < totalPages) {
        currentPage++;
        displayAttendanceSheet();
    }
}

function filterAttendance() {
    const startDate = document.getElementById('start-date').value;
    const endDate = document.getElementById('end-date').value;
    const subject = document.getElementById('subject-filter').value;
    const status = document.getElementById('status-filter').value;
    const searchTerm = document.getElementById('search-input').value.toLowerCase();
    
    filteredAttendanceData = allAttendanceData.filter(record => {
        // Date filter
        if (startDate && record.scan_date < startDate) return false;
        if (endDate && record.scan_date > endDate) return false;
        
        // Subject filter
        if (subject && record.subject !== subject) return false;
        
        // Status filter
        if (status && record.status !== status) return false;
        
        // Search filter
        if (searchTerm) {
            const searchMatch = record.name.toLowerCase().includes(searchTerm) ||
                              record.roll_number.toLowerCase().includes(searchTerm);
            if (!searchMatch) return false;
        }
        
        return true;
    });
    
    currentPage = 1;
    displayAttendanceSheet();
    updateStatistics();
}

function clearFilters() {
    document.getElementById('start-date').value = '';
    document.getElementById('end-date').value = '';
    document.getElementById('subject-filter').value = '';
    document.getElementById('status-filter').value = '';
    document.getElementById('search-input').value = '';
    
    filteredAttendanceData = [...allAttendanceData];
    currentPage = 1;
    displayAttendanceSheet();
    updateStatistics();
    
    showToast('Filters cleared', 'info');
}

function applyFilters() {
    filterAttendance();
    showToast('Filters applied', 'success');
}

function sortTable(column) {
    if (sortColumn === column) {
        sortDirection = sortDirection === 'asc' ? 'desc' : 'asc';
    } else {
        sortColumn = column;
        sortDirection = 'asc';
    }
    
    filteredAttendanceData.sort((a, b) => {
        let aVal = a[column];
        let bVal = b[column];
        
        // Handle null/undefined values
        if (!aVal) return sortDirection === 'asc' ? 1 : -1;
        if (!bVal) return sortDirection === 'asc' ? -1 : 1;
        
        // Convert to string for comparison
        aVal = String(aVal).toLowerCase();
        bVal = String(bVal).toLowerCase();
        
        if (sortDirection === 'asc') {
            return aVal > bVal ? 1 : -1;
        } else {
            return aVal < bVal ? 1 : -1;
        }
    });
    
    // Update sort indicators
    document.querySelectorAll('th').forEach(th => {
        th.classList.remove('sorted-asc', 'sorted-desc');
    });
    
    const sortedTh = document.querySelector(`th[onclick="sortTable('${column}')"]`);
    if (sortedTh) {
        sortedTh.classList.add(`sorted-${sortDirection}`);
    }
    
    displayAttendanceSheet();
}

function formatDate(dateString) {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return dateString || 'N/A';
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

function showLoading(show) {
    const loadingEl = document.getElementById('attendance-loading');
    const tableEl = document.querySelector('#attendance-sheet-view .table-container table');
    
    if (loadingEl) {
        loadingEl.style.display = show ? 'block' : 'none';
    }
    if (tableEl) {
        tableEl.style.display = show ? 'none' : 'table';
    }
}

function showEmptyState(show) {
    const emptyEl = document.getElementById('attendance-empty');
    const tableEl = document.querySelector('#attendance-sheet-view .table-container table');
    
    if (emptyEl) {
        emptyEl.style.display = show ? 'block' : 'none';
    }
    if (tableEl) {
        tableEl.style.display = show ? 'none' : 'table';
    }
}

let editingAttendanceId = null;

function editAttendanceRecord(recordId) {
    const record = allAttendanceData.find(r => r.id === recordId);
    if (!record) {
        showToast('Record not found', 'error');
        return;
    }
    
    editingAttendanceId = recordId;
    document.getElementById('edit-att-name').value = record.name || 'N/A';
    document.getElementById('edit-att-subject').value = record.subject || 'General';
    document.getElementById('edit-att-status').value = record.status || 'Present';
    document.getElementById('edit-att-time-in').value = record.scan_time || '';
    document.getElementById('edit-att-time-out').value = record.scan_time_out || '';
    
    openModal('attendance-edit-modal');
}

async function saveAttendanceEdit() {
    if (!editingAttendanceId) return;
    
    const updates = {
        subject: document.getElementById('edit-att-subject').value,
        status: document.getElementById('edit-att-status').value,
        scan_time: document.getElementById('edit-att-time-in').value,
        scan_time_out: document.getElementById('edit-att-time-out').value
    };
    
    try {
        const response = await makeAuthenticatedRequest(`/api/attendance/${editingAttendanceId}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(updates)
        });
        
        if (response.ok) {
            showToast('Attendance record updated', 'success');
            closeModal('attendance-edit-modal');
            loadAttendanceSheet();
        } else {
            const data = await response.json();
            showToast(data.message || 'Update failed', 'error');
        }
    } catch (error) {
        console.error('Failed to save attendance edit:', error);
        showToast('System error occurred', 'error');
    }
}

async function updateAttendanceRecord(recordId, updates) {
    try {
        const response = await makeAuthenticatedRequest(`/api/attendance/${recordId}`, {
            method: 'PUT',
            body: JSON.stringify(updates)
        });
        
        if (response && response.ok) {
            showToast('Record updated successfully', 'success');
            loadAttendanceSheet(); // Reload data
        } else {
            showToast('Failed to update record', 'error');
        }
    } catch (error) {
        console.error('Failed to update attendance record:', error);
        showToast('Failed to update record', 'error');
    }
}

async function deleteAttendanceRecord(recordId) {
    if (!confirm('Are you sure you want to delete this attendance record?')) {
        return;
    }
    
    try {
        const response = await makeAuthenticatedRequest(`/api/attendance/${recordId}`, {
            method: 'DELETE'
        });
        
        if (response && response.ok) {
            showToast('Record deleted successfully', 'success');
            loadAttendanceSheet(); // Reload data
        } else {
            showToast('Failed to delete record', 'error');
        }
    } catch (error) {
        console.error('Failed to delete attendance record:', error);
        showToast('Failed to delete record', 'error');
    }
}

async function exportAttendanceSheet() {
    try {
        const response = await makeAuthenticatedRequest('/api/attendance/export?format=csv');
        if (response && response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `attendance_sheet_${new Date().toISOString().split('T')[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            window.URL.revokeObjectURL(url);
            document.body.removeChild(a);
            showToast('Attendance sheet exported successfully', 'success');
        }
    } catch (error) {
        console.error('Failed to export attendance sheet:', error);
        showToast('Failed to export attendance sheet', 'error');
    }
}

// --- REFINED REPORTS MODULE ---

let activeReportType = 'daily';

/**
 * Loads report cards into the reports grid
 */
async function loadReports() {
    try {
        const response = await fetch('/api/reports');
        const reports = await response.json();
        const container = document.getElementById('reports-container');
        if (!container) return;
        
        container.innerHTML = '';
        reports.forEach(report => {
            const card = document.createElement('div');
            card.className = `report-card ${report.color || 'blue'}`;
            card.innerHTML = `
                <div class="report-icon"><i class="${report.icon}"></i></div>
                <h3>${report.title}</h3>
                <p>${report.description}</p>
                <div class="report-card-footer">
                    <button class="btn-primary report-btn" onclick="openReportPreview('${report.type}')">
                        <i class="fas fa-eye"></i> Preview Report
                    </button>
                </div>
            `;
            container.appendChild(card);
        });
    } catch (e) { console.error('Load reports error:', e); }
}

/**
 * Opens the modal and fetches data for preview
 */
async function openReportPreview(type) {
    activeReportType = type;
    const date = document.getElementById('report-main-date').value || new Date().toISOString().split('T')[0];
    const subject = document.getElementById('report-main-subject').value || 'All';
    const previewContainer = document.getElementById('report-preview-container');
    
    document.getElementById('report-modal-title').textContent = `${type.toUpperCase()} Report Preview (${subject})`;
    previewContainer.innerHTML = '<div class="loading-spinner">Generating preview...</div>';
    openModal('report-modal');
    
    try {
        const url = `/api/reports/${type}?date=${date}&subject=${subject}&month=${date.substring(0,7)}`;
        const response = await fetch(url);
        const data = await response.json();
        
        if (data.status === 'error') throw new Error(data.message);
        
        renderReportPreview(data);
    } catch (e) {
        previewContainer.innerHTML = `<div class="error-msg">Failed to load report data: ${e.message}</div>`;
    }
}

/**
 * Renders the fetched data into the modal table
 */
function renderReportPreview(data) {
    const container = document.getElementById('report-preview-container');
    
    // Handle Analytics report structure
    if (activeReportType === 'analytics') {
        const stats = data.overall_stats || [];
        if (stats.length === 0) {
            container.innerHTML = '<div class="no-data">No performance data available.</div>';
            return;
        }

        let html = `
            <div class="analytics-meta">Total Working Days: ${data.total_working_days || 0}</div>
            <table class="preview-table">
                <thead>
                    <tr>
                        <th>Student Name</th>
                        <th>Roll Number</th>
                        <th>Department</th>
                        <th>Days Present</th>
                        <th>Attendance %</th>
                    </tr>
                </thead>
                <tbody>
        `;

        stats.forEach(row => {
            const p = Math.round(row.percentage || 0);
            const color = p >= 75 ? 'var(--status-present)' : 'var(--status-absent)';
            html += `
                <tr>
                    <td>${row.name}</td>
                    <td>${row.roll_number}</td>
                    <td>${row.department}</td>
                    <td>${row.days_present}</td>
                    <td>
                        <div style="display:flex; align-items:center; gap:10px;">
                            <div style="flex:1; height:8px; background:rgba(255,255,255,0.1); border-radius:4px; overflow:hidden;">
                                <div style="width:${p}%; height:100%; background:${color};"></div>
                            </div>
                            <span style="font-weight:bold; color:${color}">${p}%</span>
                        </div>
                    </td>
                </tr>
            `;
        });
        html += '</tbody></table>';
        container.innerHTML = html;
        return;
    }

    // Handle standard list reports
    if (!data || data.length === 0) {
        container.innerHTML = '<div class="no-data">No records found for the selected criteria.</div>';
        return;
    }
    
    let tableHtml = `
        <table class="preview-table">
            <thead>
                <tr>
                    <th>Name</th>
                    <th>Roll No</th>
                    <th>Date</th>
                    <th>Time</th>
                    <th>Subject</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
    `;
    
    data.forEach(row => {
        tableHtml += `
            <tr>
                <td>${row.name}</td>
                <td>${row.roll_number}</td>
                <td>${row.scan_date}</td>
                <td>${row.scan_time}</td>
                <td>${row.subject || 'N/A'}</td>
                <td><span class="status-badge ${row.status?.toLowerCase()}">${row.status}</span></td>
            </tr>
        `;
    });
    
    tableHtml += '</tbody></table>';
    container.innerHTML = tableHtml;
}

/**
 * Triggers document download
 */
function exportReport(format) {
    const date = document.getElementById('report-main-date').value || new Date().toISOString().split('T')[0];
    const subject = document.getElementById('report-main-subject').value || 'All';
    
    const url = `/api/reports/export/${format}?subject=${subject}&date=${date}`;
    window.location.href = url;
    showToast(`Generating ${format.toUpperCase()} export...`, 'success');
}

/**
 * Opens printable HTML view
 */
function printReport() {
    const date = document.getElementById('report-main-date').value || new Date().toISOString().split('T')[0];
    const subject = document.getElementById('report-main-subject').value || 'All';
    
    const url = `/reports/printable?type=${activeReportType}&subject=${subject}&date=${date}`;
    window.open(url, '_blank');
}

// Load Analytics
async function loadAnalytics() {
    try {
        const response = await makeAuthenticatedRequest('/api/analytics');
        if (response && response.ok) {
            const analytics = await response.json();
            displayAnalytics(analytics);
        }
    } catch (error) {
        console.error('Failed to load analytics:', error);
    }
}

function displayAnalytics(analytics) {
    updateAttendanceChart(analytics.trends);
    updateDepartmentStats(analytics.departments);
    updateWeeklyAttendance(analytics.weekly);
}

function updateAttendanceChart(trends) {
    const ctx = document.getElementById('attendanceTrendsChart');
    if (!ctx) return;
    
    new Chart(ctx, {
        type: 'line',
        data: {
            labels: trends.labels,
            datasets: [{
                label: 'Attendance %',
                data: trends.data,
                borderColor: '#00d2ff',
                backgroundColor: 'rgba(0, 210, 255, 0.1)',
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    labels: { color: '#ffffff' }
                }
            },
            scales: {
                y: {
                    beginAtZero: true,
                    max: 100,
                    ticks: { color: '#ffffff' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                },
                x: {
                    ticks: { color: '#ffffff' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                }
            }
        }
    });
}

function updateDepartmentStats(departments) {
    const container = document.getElementById('department-stats');
    if (!container) return;
    
    container.innerHTML = '';
    departments.forEach(dept => {
        const statCard = document.createElement('div');
        statCard.className = 'stat-card';
        statCard.innerHTML = `
            <h4>${dept.name}</h4>
            <p>${dept.attendance}% Attendance</p>
            <small>${dept.total_students} Students</small>
        `;
        container.appendChild(statCard);
    });
}

function updateWeeklyAttendance(weekly) {
    const container = document.getElementById('weekly-attendance');
    if (!container) return;
    
    container.innerHTML = '';
    weekly.forEach(day => {
        const dayCard = document.createElement('div');
        dayCard.className = 'day-stat';
        dayCard.innerHTML = `
            <h5>${day.day}</h5>
            <div class="progress-bar">
                <div class="progress-fill" style="width: ${day.percentage}%"></div>
            </div>
            <small>${day.present}/${day.total} Present</small>
        `;
        container.appendChild(dayCard);
    });
}

// Real-time Updates
function startRealTimeUpdates() {
    setInterval(() => {
        if (document.getElementById('dashboard-view').classList.contains('active')) {
            loadDashboardData();
        }
    }, 30000);
    
    setInterval(() => {
        if (document.getElementById('dashboard-view').classList.contains('active')) {
            loadAttendanceLogs();
        }
    }, 10000);
    
    setInterval(() => {
        if (document.getElementById('dashboard-view').classList.contains('active')) {
            updateLastScannedCard();
        }
    }, 5000);
}

// Load Attendance Logs
async function loadAttendanceLogs() {
    try {
        const response = await fetch('/api/attendance/recent');
        if (response && response.ok) {
            const logs = await response.json();
            console.log('Recent logs:', logs);
            displayAttendanceLogs(logs);
        }
    } catch (error) {
        console.error('Failed to load attendance logs:', error);
    }
}

function displayAttendanceLogs(logs) {
    const tbody = document.getElementById('attendance-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    
    logs.forEach(log => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${log.name}</td>
            <td>${log.department || 'N/A'}-${log.year || ''}</td>
            <td>${log.uid}</td>
            <td>${log.subject}</td>
            <td>${log.time_in}</td>
            <td>${log.time_out || '-'}</td>
            <td><span class="status-badge ${log.status.toLowerCase()}">${log.status}</span></td>
        `;
        tbody.appendChild(row);
    });
    
    // Check for unread notifications too
    updateNotificationCount();
}

// --- NOTIFICATION SYSTEM FUNCTIONS ---

async function loadNotifications() {
    const list = document.getElementById('notifications-list');
    if (!list) return;
    
    try {
        const response = await fetch('/api/notifications');
        const notifications = await response.json();
        
        if (notifications.length === 0) {
            list.innerHTML = '<div class="no-data">No alerts found.</div>';
            return;
        }
        
        list.innerHTML = '';
        notifications.forEach(n => {
            const item = document.createElement('div');
            item.className = `notif-item ${n.status.toLowerCase()}`;
            item.innerHTML = `
                <div class="notif-icon ${n.type.toLowerCase().replace(' ', '-')}">
                    <i class="${n.type === 'Absence' ? 'fas fa-user-times' : 'fas fa-exclamation-triangle'}"></i>
                </div>
                <div class="notif-content">
                    <div class="notif-header">
                        <strong>${n.title}</strong>
                        <span class="notif-time">${getTimeAgo(new Date(n.sent_at).getTime()/1000)}</span>
                    </div>
                    <p>${n.message}</p>
                    <small>Student: ${n.student_name || 'System'}</small>
                </div>
            `;
            list.appendChild(item);
        });
        
        updateNotificationCount(notifications.filter(n => n.status === 'Unread').length);
    } catch (e) {
        console.error('Failed to load notifications:', e);
        list.innerHTML = '<div class="error-msg">Failed to connect to notification server.</div>';
    }
}

async function triggerTestNotification() {
    const type = document.getElementById('test-notif-type').value;
    const studentId = document.getElementById('test-notif-student-id').value;
    
    if (!studentId) {
        showToast('Please enter a student ID', 'error');
        return;
    }
    
    try {
        const response = await fetch('/api/notifications/trigger-test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ type, student_id: studentId })
        });
        const data = await response.json();
        
        if (data.status === 'success') {
            showToast(data.message, 'success');
            closeModal('test-notif-modal');
            loadNotifications();
        } else {
            showToast(data.message, 'error');
        }
    } catch (e) {
        showToast('Failed to trigger notification', 'error');
    }
}

function updateNotificationCount(count = null) {
    const badge = document.getElementById('nav-notif-count');
    if (!badge) return;
    
    if (count !== null) {
        badge.textContent = count;
        badge.style.display = count > 0 ? 'inline-block' : 'none';
        return;
    }
    
    // Background refresh count
    fetch('/api/notifications')
        .then(r => r.json())
        .then(notifs => {
            const unreadCount = notifs.filter(n => n.status === 'Unread').length;
            badge.textContent = unreadCount;
            badge.style.display = unreadCount > 0 ? 'inline-block' : 'none';
        });
}

// Update Last Scanned Card
async function updateLastScannedCard() {
    try {
        const response = await fetch('/api/rfid/last-scanned');
        const data = await response.json();
        
        if (data.uid && data.timestamp) {
            const timeAgo = getTimeAgo(data.timestamp);
            const displayName = data.name || `UID: ${data.uid}`;
            document.getElementById('last-scan-name').textContent = displayName;
            document.getElementById('last-scan-time').textContent = timeAgo;
            
            const container = document.getElementById('last-scan-container');
            container.classList.add('pulse-animation');
            setTimeout(() => {
                container.classList.remove('pulse-animation');
            }, 2000);
        }
    } catch (error) {
        console.error('Failed to update last scanned card:', error);
    }
}

function getTimeAgo(timestamp) {
    const now = Date.now() / 1000;
    const diff = now - timestamp;
    
    if (diff < 60) return 'Just now';
    if (diff < 3600) return `${Math.floor(diff / 60)} min ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)} hours ago`;
    return `${Math.floor(diff / 86400)} days ago`;
}

// Clear Logs
function clearLogs() {
    if (confirm('Are you sure you want to clear all attendance logs?')) {
        makeAuthenticatedRequest('/api/attendance/clear-logs', {
            method: 'POST'
        })
        .then(response => {
            if (response && response.ok) {
                showToast('Logs cleared successfully', 'success');
                loadAttendanceLogs();
            }
        })
        .catch(error => {
            console.error('Failed to clear logs:', error);
            showToast('Failed to clear logs', 'error');
        });
    }
}

// Refresh Data
function refreshData() {
    const activeView = document.querySelector('.view-content.active');
    const viewId = activeView.id;
    
    switch(viewId) {
        case 'dashboard-view':
            loadDashboardData();
            loadAttendanceLogs();
            updateLastScannedCard();
            break;
        case 'attendance-sheet-view':
            loadAttendanceSheet();
            break;
        case 'students-view':
            loadStudents();
            break;
        case 'users-view':
            loadUsers();
            break;
        case 'reports-view':
            loadReports();
            break;
        case 'analytics-view':
            loadAnalytics();
            break;
        case 'manage-classes-view':
            loadDepts();
            break;
        case 'profile-view':
            loadProfile();
            break;
        case 'settings-view':
            loadConfig();
            break;
    }
    
    showToast('Data refreshed', 'success');
}

// Navigation and UI Functions
function setupNavigation() {
    const navLinks = document.querySelectorAll('.nav-link');
    const views = document.querySelectorAll('.view-content');
    
    navLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            
            const target = this.getAttribute('data-target');
            if (!target) return;

            // Use the centralized showView function if available, otherwise fallback
            if (window.showView) {
                window.showView(`${target}-view`);
            } else {
                navLinks.forEach(l => l.classList.remove('active'));
                this.classList.add('active');
                
                views.forEach(view => {
                    view.classList.remove('active');
                    if (view.id === `${target}-view`) {
                        view.classList.add('active');
                    }
                });
            }
        });
    });
}

function setupEventListeners() {
    const photoInput = document.getElementById('profile-photo-input');
    if (photoInput) {
        photoInput.addEventListener('change', uploadProfilePhoto);
    }
    
    const csvInput = document.getElementById('csv-file-input');
    if (csvInput) {
        csvInput.addEventListener('change', uploadCSV);
    }
}

// Modal Functions
function openModal(modalId) {
    document.getElementById(modalId).style.display = 'flex';
}

function closeModal(modalId = null) {
    if (modalId) {
        document.getElementById(modalId).style.display = 'none';
    } else {
        document.querySelectorAll('.modal').forEach(modal => {
            modal.style.display = 'none';
        });
    }
}

// Toast Notifications
function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    
    let icon = 'info-circle';
    if (type === 'success') icon = 'check-circle';
    if (type === 'error') icon = 'exclamation-circle';
    if (type === 'warning') icon = 'exclamation-triangle';
    
    toast.innerHTML = `<i class="fas fa-${icon}" style="margin-right:8px;"></i> ${message}`;
    
    const container = document.getElementById('toast-container');
    if (container) {
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 4900); // Wait for the 4.5s CSS animation to complete
    } else {
        console.warn('Toast container not found:', message);
    }
}

async function loadDashboardData() {
    if (!currentUser) return;

    if (currentUser.role === 'Student') {
        try {
            const response = await fetch('/api/student/dashboard', { headers: getAuthHeaders() });
            const data = await response.json();
            
            if (data.status === 'success') {
                const s = data.stats;
                
                // Override card labels and values
                const blueCardGroup = document.querySelector('.stat-card.blue');
                if (blueCardGroup) {
                    blueCardGroup.querySelector('h3').textContent = 'Classes Attended';
                    blueCardGroup.querySelector('small').textContent = 'Total sessions';
                    document.getElementById('total-students').textContent = s.total_present;
                }
                
                const greenCardGroup = document.querySelector('.stat-card.green');
                if (greenCardGroup) {
                    greenCardGroup.querySelector('h3').textContent = "Today's Status";
                    document.getElementById('present-today').textContent = s.present_today ? 'Present' : 'Absent';
                    document.getElementById('attendance-rate').textContent = s.present_today ? 'Scanned successfully' : 'Not scanned yet';
                }
                
                const orangeCardGroup = document.querySelector('.stat-card.orange');
                if (orangeCardGroup) {
                    orangeCardGroup.querySelector('h3').textContent = 'Overall %';
                    orangeCardGroup.querySelector('small').textContent = 'Attendance rate';
                    document.getElementById('late-arrivals').textContent = `${s.overall_percentage}%`;
                }
                
                const purpleCardGroup = document.querySelector('.stat-card.purple');
                if (purpleCardGroup) {
                    purpleCardGroup.querySelector('h3').textContent = 'Working Days';
                    purpleCardGroup.querySelector('small').textContent = 'Total active days';
                    document.getElementById('weekly-attendance').textContent = s.total_working_days;
                }
                
                const redCard = document.querySelector('.stat-card.red');
                const cyanCard = document.querySelector('.stat-card.cyan');
                if (redCard) redCard.style.display = 'none';
                if (cyanCard) cyanCard.style.display = 'none';
                
                updateDashboardUserInfo();
                
                // Show recent scans
                if (data.recent_scans && data.recent_scans.length > 0) {
                    const lastScan = data.recent_scans[0];
                    document.getElementById('last-scan-name').textContent = lastScan.subject;
                    document.getElementById('last-scan-time').textContent = lastScan.scan_time;
                } else {
                    document.getElementById('last-scan-name').textContent = 'No records';
                    document.getElementById('last-scan-time').textContent = '-';
                }
            } else {
                showToast(data.message || 'Failed to load student dashboard', 'error');
            }
        } catch (error) {
             console.error('Failed to load student data:', error);
        }
        return;
    }

    // Original staff logic continues
    const subjectSelect = document.getElementById('current-subject-select');
    if (currentUser.role === 'Teacher' && currentUser.assigned_subject !== 'All') {
        if (subjectSelect) {
            subjectSelect.value = currentUser.assigned_subject;
            subjectSelect.disabled = true;
        }
    }
    
    // Restore red and cyan cards if they were hidden by student view previously
    const redCard = document.querySelector('.stat-card.red');
    const cyanCard = document.querySelector('.stat-card.cyan');
    if (redCard) redCard.style.display = 'flex';
    if (cyanCard) cyanCard.style.display = 'flex';

    // Restore default labels
    const blueCardGroup = document.querySelector('.stat-card.blue');
    if (blueCardGroup) {
        blueCardGroup.querySelector('h3').textContent = 'Total Students';
        blueCardGroup.querySelector('small').textContent = 'Registered students';
    }
    const greenCardGroup = document.querySelector('.stat-card.green');
    if (greenCardGroup) {
         greenCardGroup.querySelector('h3').textContent = 'Present Today';
    }
    const orangeCardGroup = document.querySelector('.stat-card.orange');
    if (orangeCardGroup) {
        orangeCardGroup.querySelector('h3').textContent = 'Late Arrivals';
        orangeCardGroup.querySelector('small').textContent = "Today's late count";
    }
    const purpleCardGroup = document.querySelector('.stat-card.purple');
    if (purpleCardGroup) {
        purpleCardGroup.querySelector('h3').textContent = 'This Week';
        purpleCardGroup.querySelector('small').textContent = 'Average attendance';
    }
    
    const subject = subjectSelect?.value || 'General';
    try {
        const statsResponse = await fetch(`/api/stats?subject=${subject}`);
        const statsData = await statsResponse.json();
        
        document.getElementById('total-students').textContent = statsData.total_students || 0;
        document.getElementById('present-today').textContent = statsData.present_today || 0;
        document.getElementById('late-arrivals').textContent = statsData.late_arrivals || 0;
        
        const sessionName = document.getElementById('active-session-name');
        if (sessionName) sessionName.textContent = statsData.active_session || 'General';
        
        const totalStudents = statsData.total_students || 0;
        const presentToday = statsData.present_today || 0;
        const rate = totalStudents > 0 ? Math.round((presentToday / totalStudents) * 100) : 0;
        document.getElementById('attendance-rate').textContent = `${rate}% attendance`;
        
        const absent = totalStudents - presentToday;
        document.getElementById('absent-today').textContent = absent > 0 ? absent : 0;
        
        updateDashboardUserInfo();
        
        const analyticsResponse = await fetch('/api/analytics');
        const analyticsData = await analyticsResponse.json();
        
        if (analyticsData.status === 'success') {
            initializeDashboardCharts(statsData, analyticsData);
            updateLowAttendanceAlerts(analyticsData.at_risk);
        }
    } catch (error) {
        console.error('Failed to load dashboard data:', error);
    }
}

function initializeDashboardCharts(stats, analytics) {
    // 1. Weekly Trend (Line Chart)
    renderChart('attendanceTrendsChart', 'line', {
        labels: analytics.weekly.labels,
        datasets: [{
            label: 'Attendance',
            data: analytics.weekly.values,
            borderColor: '#00d2ff',
            backgroundColor: 'rgba(0, 210, 255, 0.1)',
            tension: 0.4,
            fill: true
        }]
    }, { showYMax: false });

    // 2. Department Distribution (Doughnut Chart)
    renderChart('departmentChart', 'doughnut', {
        labels: analytics.departments.labels,
        datasets: [{
            data: analytics.departments.values,
            backgroundColor: ['#00d2ff', '#9c27b0', '#4caf50', '#ff9800', '#f44336']
        }]
    }, { showLegend: true });

    // 3. Today's Status (Bar Chart)
    const absent = (stats.total_students || 0) - (stats.present_today || 0);
    renderChart('todayStatusChart', 'bar', {
        labels: ['Present', 'Late', 'Absent'],
        datasets: [{
            label: 'Count',
            data: [stats.present_today || 0, stats.late_arrivals || 0, absent],
            backgroundColor: ['#4caf50', '#ff9800', '#f44336']
        }]
    });

    // 4. Monthly Comparison (Bar Chart)
    renderChart('monthlyChart', 'bar', {
        labels: analytics.monthly.labels,
        datasets: [{
            label: 'Attendance Count',
            data: analytics.monthly.values,
            backgroundColor: '#9d50bb'
        }]
    });

    // 5. Individual Performance (Horizontal Bar Chart)
    renderChart('individualPerformanceChart', 'bar', {
        labels: analytics.performance.map(p => p.name),
        datasets: [{
            label: 'Attendance %',
            data: analytics.performance.map(p => p.percentage),
            backgroundColor: analytics.performance.map(p => p.percentage >= 75 ? '#00d2ff' : '#f44336')
        }]
    }, { horizontal: true, showYMax: 100 });
}

/**
 * Utility function to handle chart rendering and replacement
 */
function renderChart(canvasId, type, data, options = {}) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    // Destroy existing chart to prevent canvas redraw issues
    const existingChart = Chart.getChart(canvasId);
    if (existingChart) existingChart.destroy();

    new Chart(ctx, {
        type: type,
        data: data,
        options: {
            indexAxis: options.horizontal ? 'y' : 'x',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { 
                    display: options.showLegend || false,
                    labels: { color: '#ccc' }
                }
            },
            scales: type !== 'doughnut' ? {
                y: {
                    beginAtZero: true,
                    max: options.showYMax || undefined,
                    ticks: { color: '#ccc' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                },
                x: {
                    ticks: { color: '#ccc' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' }
                }
            } : {}
        }
    });
}

/**
 * Populates the low attendance alerts section
 */
function updateLowAttendanceAlerts(atRisk) {
    const container = document.getElementById('low-attendance-alerts');
    if (!container) return;
    
    container.innerHTML = '';
    
    if (!atRisk || atRisk.length === 0) {
        container.innerHTML = '<div class="no-alerts">All students satisfy >75% attendance.</div>';
        return;
    }
    
    atRisk.forEach(student => {
        const item = document.createElement('div');
        item.className = 'alert-item';
        item.innerHTML = `
            <div class="alert-info">
                <strong>${student.name}</strong>
                <span>Roll: ${student.roll || 'N/A'}</span>
            </div>
            <div class="alert-value">${student.percentage}%</div>
        `;
        container.appendChild(item);
    });
}
/**
 * Updates the user info displayed on the dashboard
 */
function updateDashboardUserInfo() {
    if (currentUser) {
        document.getElementById('dashboard-user-name').textContent = 
            currentUser.first_name || currentUser.username || 'User';
        document.getElementById('dashboard-user-role').textContent = 
            currentUser.role || 'User';
        document.getElementById('last-login').textContent = 'Today';
        document.getElementById('active-days').textContent = '7';
    }
}

// Quick Actions Functions
async function simulateRFIDScan() {
    const mockUIDs = ['A3B2C1D0E5F6', 'B4C3D2E1F6A5', 'C5D4E3F2A6B7'];
    const randomUID = mockUIDs[Math.floor(Math.random() * mockUIDs.length)];
    
    try {
        const currentSubject = document.getElementById('current-subject-select')?.value || 'General';
        const response = await fetch(`/api/simulate/${randomUID}?subject=${currentSubject}`);
        const data = await response.json();
        
        if (data.status === 'success') {
            document.getElementById('last-scan-name').textContent = data.name;
            document.getElementById('last-scan-time').textContent = new Date().toLocaleTimeString();
            showToast(data.message, 'success');
            loadDashboardData();
        } else if (data.status === 'duplicate') {
            showToast(data.message, 'warning');
        } else {
            showToast(data.message, 'error');
        }
    } catch (error) {
        console.error('Simulation error:', error);
        showToast('Failed to simulate RFID scan', 'error');
    }
}

function exportAttendance() {
    showToast('Export feature coming soon!', 'info');
}

// Enhanced Student Management
let allStudentsData = [];
let filteredStudentsData = [];
let currentStudentPage = 1;
let studentsPerPage = 20;
let studentSortColumn = 'name';
let studentSortDirection = 'asc';
let editingStudentId = null;

async function loadStudents() {
    console.log('Loading students...');
    showStudentsLoading(true);
    try {
        const response = await makeAuthenticatedRequest('/api/students');
        console.log('Students response:', response);
        
        if (response && response.ok) {
            const students = await response.json();
            console.log('Students data:', students);
            
            allStudentsData = students || [];
            filteredStudentsData = [...allStudentsData];
            
            console.log('Total students loaded:', allStudentsData.length);
            displayStudents();
            updateStudentStatistics();
        } else {
            console.log('Failed to load students - response not ok');
            showStudentsEmpty(true);
        }
    } catch (error) {
        console.error('Failed to load students:', error);
        showStudentsEmpty(true);
    } finally {
        showStudentsLoading(false);
    }
}

function displayStudents() {
    const tbody = document.getElementById('students-table-body');
    if (!tbody) {
        console.error('Students table body not found!');
        return;
    }
    
    console.log('Displaying students, total:', filteredStudentsData.length);
    
    if (filteredStudentsData.length === 0) {
        showStudentsEmpty(true);
        return;
    }
    
    showStudentsEmpty(false);
    
    // Calculate pagination
    const startIndex = (currentStudentPage - 1) * studentsPerPage;
    const endIndex = startIndex + studentsPerPage;
    const pageData = filteredStudentsData.slice(startIndex, endIndex);
    
    console.log('Page data:', pageData);
    
    tbody.innerHTML = '';
    
    pageData.forEach((student, index) => {
        console.log('Processing student:', student);
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>
                ${student.photo_url ? 
                    `<img src="${student.photo_url}" alt="${student.name}" class="student-photo">` : 
                    `<div class="student-photo-placeholder"><i class="fas fa-user"></i></div>`
                }
            </td>
            <td>
                <div class="student-info">
                    <div class="student-name">${student.name || 'N/A'}</div>
                    <div class="student-details">${student.email || 'No email'}</div>
                </div>
            </td>
            <td>${student.roll_number || 'N/A'}</td>
            <td>
                ${student.rfid_uid ? 
                    `<span class="rfid-badge">${student.rfid_uid}</span>` : 
                    '<span class="no-rfid">Not Assigned</span>'
                }
            </td>
            <td><span class="dept-badge">${student.department || 'N/A'}</span></td>
            <td><span class="year-badge">${student.year || 'N/A'}</span></td>
            <td>${student.email || '-'}</td>
            <td>
                <span class="status-badge ${student.status?.toLowerCase() || 'active'}">${student.status || 'Active'}</span>
            </td>
            <td>
                <div class="action-buttons">
                    <button class="btn-action btn-edit" onclick="editStudent(${student.id})" title="Edit">
                        <i class="fas fa-edit"></i>
                    </button>
                    <button class="btn-action btn-delete" onclick="deleteStudent(${student.id})" title="Delete">
                        <i class="fas fa-trash"></i>
                    </button>
                </div>
            </td>
        `;
        tbody.appendChild(row);
        console.log('Added row for student:', student.name);
    });
    
    console.log('Total rows added:', tbody.children.length);
    updateStudentPagination();
}

function updateStudentStatistics() {
    const totalStudents = filteredStudentsData.length;
    const activeStudents = filteredStudentsData.filter(s => s.status === 'Active').length;
    const inactiveStudents = filteredStudentsData.filter(s => s.status === 'Inactive').length;
    const rfidAssigned = filteredStudentsData.filter(s => s.rfid_uid).length;
    
    const totalEl = document.getElementById('students-total-count');
    const activeEl = document.getElementById('students-active-count');
    const inactiveEl = document.getElementById('students-inactive-count');
    const rfidEl = document.getElementById('students-rfid-count');
    const countEl = document.getElementById('students-count');
    
    if (totalEl) totalEl.textContent = totalStudents;
    if (activeEl) activeEl.textContent = activeStudents;
    if (inactiveEl) inactiveEl.textContent = inactiveStudents;
    if (rfidEl) rfidEl.textContent = rfidAssigned;
    if (countEl) countEl.textContent = `${totalStudents} Students`;
}

function updateStudentPagination() {
    const totalPages = Math.ceil(filteredStudentsData.length / studentsPerPage);
    const pageInfo = document.getElementById('students-page-info');
    const prevBtn = document.getElementById('students-prev-btn');
    const nextBtn = document.getElementById('students-next-btn');
    
    pageInfo.textContent = `Page ${currentStudentPage} of ${totalPages}`;
    prevBtn.disabled = currentStudentPage === 1;
    nextBtn.disabled = currentStudentPage === totalPages || totalPages === 0;
}

function previousStudentPage() {
    if (currentStudentPage > 1) {
        currentStudentPage--;
        displayStudents();
    }
}

function nextStudentPage() {
    const totalPages = Math.ceil(filteredStudentsData.length / studentsPerPage);
    if (currentStudentPage < totalPages) {
        currentStudentPage++;
        displayStudents();
    }
}

function filterStudents() {
    const department = document.getElementById('filter-dept').value;
    const year = document.getElementById('filter-year').value;
    const status = document.getElementById('filter-status').value;
    const searchTerm = document.getElementById('search-students').value.toLowerCase();
    
    filteredStudentsData = allStudentsData.filter(student => {
        // Department filter
        if (department && student.department !== department) return false;
        
        // Year filter
        if (year && student.year !== year) return false;
        
        // Status filter
        if (status && student.status !== status) return false;
        
        // Search filter
        if (searchTerm) {
            const searchMatch = student.name.toLowerCase().includes(searchTerm) ||
                              student.roll_number.toLowerCase().includes(searchTerm) ||
                              (student.rfid_uid && student.rfid_uid.toLowerCase().includes(searchTerm)) ||
                              (student.email && student.email.toLowerCase().includes(searchTerm));
            if (!searchMatch) return false;
        }
        
        return true;
    });
    
    currentStudentPage = 1;
    displayStudents();
    updateStudentStatistics();
}

function clearStudentFilters() {
    document.getElementById('filter-dept').value = '';
    document.getElementById('filter-year').value = '';
    document.getElementById('filter-status').value = '';
    document.getElementById('search-students').value = '';
    
    filteredStudentsData = [...allStudentsData];
    currentStudentPage = 1;
    displayStudents();
    updateStudentStatistics();
    
    showToast('Filters cleared', 'info');
}

function sortStudents(column) {
    if (studentSortColumn === column) {
        studentSortDirection = studentSortDirection === 'asc' ? 'desc' : 'asc';
    } else {
        studentSortColumn = column;
        studentSortDirection = 'asc';
    }
    
    filteredStudentsData.sort((a, b) => {
        let aVal = a[column];
        let bVal = b[column];
        
        // Handle null/undefined values
        if (!aVal) return studentSortDirection === 'asc' ? 1 : -1;
        if (!bVal) return studentSortDirection === 'asc' ? -1 : 1;
        
        // Convert to string for comparison
        aVal = String(aVal).toLowerCase();
        bVal = String(bVal).toLowerCase();
        
        if (studentSortDirection === 'asc') {
            return aVal > bVal ? 1 : -1;
        } else {
            return aVal < bVal ? 1 : -1;
        }
    });
    
    displayStudents();
}

function editStudent(studentId) {
    const student = allStudentsData.find(s => s.id === studentId);
    if (!student) {
        showToast('Student not found', 'error');
        return;
    }
    
    editingStudentId = studentId;
    
    // Populate modal with student data
    document.getElementById('modal-title').textContent = 'Edit Student';
    document.getElementById('modal-name').value = student.name || '';
    document.getElementById('modal-roll').value = student.roll_number || '';
    document.getElementById('modal-uid').value = student.rfid_uid || '';
    document.getElementById('modal-dept').value = student.department || '';
    document.getElementById('modal-year').value = student.year || '';
    document.getElementById('modal-email').value = student.email || '';
    document.getElementById('modal-phone').value = student.phone || '';
    document.getElementById('modal-photo').value = student.photo_url || '';
    document.getElementById('modal-status').value = student.status || 'Active';
    
    // Update photo preview
    if (student.photo_url) {
        document.getElementById('photo-preview').innerHTML = `<img src="${student.photo_url}" alt="${student.name}">`;
    }
    
    const hiddenId = document.getElementById('modal-student-id');
    if (hiddenId) hiddenId.value = studentId;
    
    openModal('student-modal');
}

function saveStudent() {
    console.log('saveStudent function called');
    
    const formData = {
        name: document.getElementById('modal-name').value.trim(),
        roll_number: document.getElementById('modal-roll').value.trim(),
        rfid_uid: document.getElementById('modal-uid').value.trim(),
        department: document.getElementById('modal-dept').value,
        year: document.getElementById('modal-year').value,
        email: document.getElementById('modal-email').value.trim(),
        phone: document.getElementById('modal-phone').value.trim(),
        photo_url: document.getElementById('modal-photo').value.trim(),
        status: document.getElementById('modal-status').value
    };
    
    console.log('Form data:', formData);
    
    // Validation
    if (!formData.name || !formData.roll_number || !formData.department || !formData.year) {
        console.log('Validation failed - missing required fields');
        showToast('Please fill in all required fields', 'error');
        return;
    }
    
    const isEdit = editingStudentId !== null;
    const url = isEdit ? `/api/students/${editingStudentId}` : '/api/students';
    const method = isEdit ? 'PUT' : 'POST';
    
    console.log('Making request to:', url, 'Method:', method);
    
    // Use regular fetch since we removed JWT for testing
    fetch(url, {
        method: method,
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify(formData)
    })
    .then(response => {
        console.log('Response received:', response);
        if (response && response.ok) {
            return response.json();
        }
        throw new Error('Failed to save student');
    })
    .then(data => {
        console.log('Response data:', data);
        if (data.status === 'success') {
            showToast(`Student ${isEdit ? 'updated' : 'added'} successfully`, 'success');
            closeModal('student-modal');
            resetStudentForm();
            loadStudents();
        } else {
            showToast(data.message || 'Failed to save student', 'error');
        }
    })
    .catch(error => {
        console.error('Failed to save student:', error);
        showToast('Failed to save student', 'error');
    });
}

function deleteStudent(studentId) {
    const student = allStudentsData.find(s => s.id === studentId);
    if (!student) return;
    
    if (!confirm(`Are you sure you want to delete ${student.name}? This action cannot be undone.`)) {
        return;
    }
    
    makeAuthenticatedRequest(`/api/students/${studentId}`, {
        method: 'DELETE'
    })
    .then(response => {
        if (response && response.ok) {
            showToast('Student deleted successfully', 'success');
            loadStudents();
        } else {
            showToast('Failed to delete student', 'error');
        }
    })
    .catch(error => {
        console.error('Failed to delete student:', error);
        showToast('Failed to delete student', 'error');
    });
}

function resetStudentForm() {
    editingStudentId = null;
    document.getElementById('modal-title').textContent = 'Register New Student';
    document.getElementById('modal-name').value = '';
    document.getElementById('modal-roll').value = '';
    document.getElementById('modal-uid').value = '';
    document.getElementById('modal-dept').value = '';
    document.getElementById('modal-year').value = '';
    document.getElementById('modal-email').value = '';
    document.getElementById('modal-phone').value = '';
    document.getElementById('modal-photo').value = '';
    document.getElementById('modal-status').value = 'Active';
    document.getElementById('photo-preview').innerHTML = '<i class="fas fa-user"></i><span>No photo</span>';
    document.getElementById('rfid-status').textContent = 'Click scan to detect RFID card';
    document.getElementById('rfid-status').className = 'rfid-status';
    
    const hiddenId = document.getElementById('modal-student-id');
    if (hiddenId) hiddenId.value = '';
}

function scanRFID() {
    const statusEl = document.getElementById('rfid-status');
    const uidInput = document.getElementById('modal-uid');
    const scanBtn = event.target;
    
    statusEl.textContent = 'Scanning for RFID card...';
    statusEl.className = 'rfid-status';
    scanBtn.disabled = true;
    scanBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Scanning...';
    
    // Start polling for RFID
    let scanAttempts = 0;
    const maxAttempts = 15; // 15 seconds max
    
    const pollRFID = async () => {
        try {
            const response = await fetch('/api/rfid/last-scanned');
            const data = await response.json();
            
            if (data.uid && data.timestamp) {
                const timeDiff = Date.now() / 1000 - data.timestamp;
                if (timeDiff < 3) { // If scanned within last 3 seconds
                    uidInput.value = data.uid;
                    statusEl.textContent = `✓ RFID detected: ${data.uid}`;
                    statusEl.className = 'rfid-status success';
                    scanBtn.disabled = false;
                    scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
                    showToast('RFID card detected successfully', 'success');
                    return;
                }
            }
            
            scanAttempts++;
            if (scanAttempts < maxAttempts) {
                statusEl.textContent = `Scanning... (${scanAttempts}/${maxAttempts})`;
                setTimeout(pollRFID, 1000);
            } else {
                statusEl.textContent = '✗ No RFID card detected. Please try again.';
                statusEl.className = 'rfid-status error';
                scanBtn.disabled = false;
                scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
                showToast('No RFID card detected. Please scan a card and try again.', 'error');
            }
        } catch (error) {
            console.error('Failed to get RFID data:', error);
            statusEl.textContent = '✗ Failed to detect RFID card';
            statusEl.className = 'rfid-status error';
            scanBtn.disabled = false;
            scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
        }
    };
    
    pollRFID();
}

function autoDetectDepartmentAndYear() {
    const rollInput = document.getElementById('modal-roll');
    const deptSelect = document.getElementById('modal-dept');
    const yearSelect = document.getElementById('modal-year');
    const rollNumber = rollInput.value.toUpperCase().trim();
    
    if (!rollNumber || rollNumber.length < 4) {
        return;
    }
    
    let deptChanged = false;
    let yearChanged = false;
    
    // Auto-detect department from roll number
    const deptPatterns = {
        'ENTC': /^(ENTC|E&TC|E&TC)/,
        'CS': /^(CS|COMP|COMPUTER)/,
        'IT': /^(IT|INFO)/,
        'MECH': /^(MECH|ME)/,
        'CIVIL': /^(CIVIL|CE)/
    };
    
    let detectedDept = null;
    for (const [dept, pattern] of Object.entries(deptPatterns)) {
        if (pattern.test(rollNumber)) {
            detectedDept = dept;
            break;
        }
    }
    
    if (detectedDept && deptSelect.value !== detectedDept) {
        deptSelect.value = detectedDept;
        deptChanged = true;
        
        // Add visual feedback
        deptSelect.classList.add('auto-detect-highlight');
        setTimeout(() => deptSelect.classList.remove('auto-detect-highlight'), 2000);
        
        showToast(`🏢 Department auto-detected: ${detectedDept}`, 'success');
    }
    
    // Auto-detect year from roll number
    // Extract year digits from roll number (look for 2-digit patterns)
    const yearMatch = rollNumber.match(/(\d{2})/);
    if (yearMatch) {
        const yearDigits = parseInt(yearMatch[1]);
        const currentYear = new Date().getFullYear() % 100;
        
        let detectedYear = null;
        
        // Logic: If year digits are current year or future, it's likely First Year
        // If year digits are current year - 1, it's likely Second Year
        // If year digits are current year - 2, it's likely Third Year
        // If year digits are current year - 3, it's likely Fourth Year
        
        if (yearDigits >= currentYear) {
            detectedYear = 'FE';
        } else if (yearDigits === currentYear - 1) {
            detectedYear = 'SE';
        } else if (yearDigits === currentYear - 2) {
            detectedYear = 'TE';
        } else if (yearDigits === currentYear - 3) {
            detectedYear = 'BE';
        }
        
        if (detectedYear && yearSelect.value !== detectedYear) {
            yearSelect.value = detectedYear;
            yearChanged = true;
            
            // Add visual feedback
            yearSelect.classList.add('auto-detect-highlight');
            setTimeout(() => yearSelect.classList.remove('auto-detect-highlight'), 2000);
            
            const yearLabels = {
                'FE': 'First Year',
                'SE': 'Second Year',
                'TE': 'Third Year',
                'BE': 'Fourth Year'
            };
            showToast(`🎓 Year auto-detected: ${yearLabels[detectedYear]}`, 'success');
        }
    }
    
    // Add success border to roll input if any auto-detection happened
    if (deptChanged || yearChanged) {
        rollInput.classList.add('auto-detect-success');
        setTimeout(() => rollInput.classList.remove('auto-detect-success'), 2000);
    }
}

// Enhanced RFID scanning with better visual feedback
function scanRFID() {
    const statusEl = document.getElementById('rfid-status');
    const uidInput = document.getElementById('modal-uid');
    const scanBtn = event.target;
    
    statusEl.textContent = '📡 Scanning for RFID card...';
    statusEl.className = 'rfid-status';
    scanBtn.disabled = true;
    scanBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Scanning...';
    
    // Add scanning animation to the input
    uidInput.classList.add('auto-detect-highlight');
    
    // Start polling for RFID
    let scanAttempts = 0;
    const maxAttempts = 15; // 15 seconds max
    
    const pollRFID = async () => {
        try {
            const response = await fetch('/api/rfid/last-scanned');
            const data = await response.json();
            
            if (data.uid && data.timestamp) {
                const timeDiff = Date.now() / 1000 - data.timestamp;
                if (timeDiff < 3) { // If scanned within last 3 seconds
                    uidInput.value = data.uid;
                    statusEl.textContent = `✅ RFID detected: ${data.uid}`;
                    statusEl.className = 'rfid-status success';
                    scanBtn.disabled = false;
                    scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
                    
                    // Add success animation
                    uidInput.classList.add('auto-detect-success');
                    setTimeout(() => uidInput.classList.remove('auto-detect-success'), 2000);
                    
                    showToast('🎯 RFID card detected successfully', 'success');
                    return;
                }
            }
            
            scanAttempts++;
            if (scanAttempts < maxAttempts) {
                statusEl.textContent = `📡 Scanning... (${scanAttempts}/${maxAttempts})`;
                setTimeout(pollRFID, 1000);
            } else {
                statusEl.textContent = '❌ No RFID card detected. Please try again.';
                statusEl.className = 'rfid-status error';
                scanBtn.disabled = false;
                scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
                uidInput.classList.remove('auto-detect-highlight');
                showToast('❌ No RFID card detected. Please scan a card and try again.', 'error');
            }
        } catch (error) {
            console.error('Failed to get RFID data:', error);
            statusEl.textContent = '❌ Failed to detect RFID card';
            statusEl.className = 'rfid-status error';
            scanBtn.disabled = false;
            scanBtn.innerHTML = '<i class="fas fa-wifi"></i> Scan';
            uidInput.classList.remove('auto-detect-highlight');
        }
    };
    
    pollRFID();
}

// Add event listeners for auto-detection
document.addEventListener('DOMContentLoaded', function() {
    const rollInput = document.getElementById('modal-roll');
    if (rollInput) {
        // Add debounced input event for real-time detection
        let debounceTimer;
        rollInput.addEventListener('input', function() {
            clearTimeout(debounceTimer);
            debounceTimer = setTimeout(autoDetectDepartmentAndYear, 500);
        });
        
        // Also detect on blur (when user leaves the field)
        rollInput.addEventListener('blur', autoDetectDepartmentAndYear);
        
        // Add visual indicator for smart input
        rollInput.placeholder = 'e.g., ENTC25001 (auto-detects dept & year)';
    }
    
    // Add manual UID entry option
    const uidInput = document.getElementById('modal-uid');
    if (uidInput) {
        uidInput.addEventListener('dblclick', function() {
            if (this.readOnly) {
                this.readOnly = false;
                this.placeholder = 'Enter UID manually...';
                this.style.background = 'rgba(255, 255, 255, 0.05)';
                this.style.borderColor = 'var(--glass-border)';
                showToast('✏️ Manual UID entry enabled. Double-click again to enable scan mode.', 'info');
            } else {
                this.readOnly = true;
                this.placeholder = 'Scan RFID or enter UID manually';
                this.style.background = 'rgba(76, 175, 80, 0.1)';
                this.style.borderColor = 'rgba(76, 175, 80, 0.3)';
                showToast('📡 Scan mode enabled. Double-click to enable manual entry.', 'info');
            }
        });
    }
});

function showStudentsLoading(show) {
    const loadingEl = document.getElementById('students-loading');
    const tableEl = document.querySelector('#students-view .table-container table');
    
    if (loadingEl) {
        loadingEl.style.display = show ? 'block' : 'none';
    }
    if (tableEl) {
        tableEl.style.display = show ? 'none' : 'table';
    }
}

function showStudentsEmpty(show) {
    const emptyEl = document.getElementById('students-empty');
    const tableEl = document.querySelector('#students-view .table-container table');
    
    if (emptyEl) {
        emptyEl.style.display = show ? 'block' : 'none';
    }
    if (tableEl) {
        tableEl.style.display = show ? 'none' : 'table';
    }
}

// Simulation functions
async function simulateScan(uid) {
    const response = await fetch(`/api/simulate/${uid}`);
    const data = await response.json();
    
    if (data.status === 'success') {
        showToast(data.message, 'success');
        loadDashboardData();
    } else {
        showToast(data.message, 'error');
    }
}

// Additional utility functions
function editUser(userId) {
    showToast(`Edit user functionality for user ${userId}`, 'info');
}

function deleteUser(userId) {
    if (confirm('Are you sure you want to delete this user?')) {
        makeAuthenticatedRequest(`/api/users/${userId}`, {
            method: 'DELETE'
        })
        .then(response => {
            if (response && response.ok) {
                showToast('User deleted successfully', 'success');
                loadUsers();
            }
        })
        .catch(error => {
            console.error('Failed to delete user:', error);
            showToast('Failed to delete user', 'error');
        });
    }
}


function clearAttendanceData() {
    if (confirm('Are you sure you want to clear all attendance data? This action cannot be undone.')) {
        makeAuthenticatedRequest('/api/attendance/clear', {
            method: 'POST'
        })
        .then(response => {
            if (response && response.ok) {
                showToast('Attendance data cleared successfully', 'success');
                loadDashboardData();
            }
        })
        .catch(error => {
            console.error('Failed to clear attendance data:', error);
            showToast('Failed to clear attendance data', 'error');
        });
    }
}

function updateGlobalSubject() {
    const subject = document.getElementById('current-subject-select').value;
    
    fetch('/api/settings/subject', {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ subject })
    })
    .then(response => response.json())
    .then(data => {
        if (data.status === 'success') {
            showToast(`Subject changed to ${subject}`, 'success');
        }
    })
    .catch(error => {
        console.error('Failed to update subject:', error);
    });
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', function() {
    checkAuth();
    setupNavigation();
    setupEventListeners();
    startRealTimeUpdates();
    
    // Initial UI check for remembered username
    const rememberedUsername = localStorage.getItem('rememberedUsername');
    if (rememberedUsername && !authToken) {
        const usernameInput = document.getElementById('login-username');
        const rememberCheckbox = document.getElementById('login-remember');
        if (usernameInput) usernameInput.value = rememberedUsername;
        if (rememberCheckbox) rememberCheckbox.checked = true;
    }
});

// Daily Sheet Functions
async function fetchDailySheet() {
    const subject = document.getElementById('current-subject-select')?.value || 'General';
    const sheetDate = document.getElementById('current-sheet-date');
    if (sheetDate) sheetDate.textContent = new Date().toLocaleDateString();
    
    const subjectDisplay = document.getElementById('current-sheet-subject-display');
    if (subjectDisplay) subjectDisplay.textContent = subject;

    try {
        const response = await fetch(`/api/attendance/daily-sheet?subject=${subject}`);
        if (response.ok) {
            const data = await response.json();
            displayDailySheet(data);
        }
    } catch (error) {
        console.error('Failed to fetch daily sheet:', error);
        showToast('Failed to load daily sheet', 'error');
    }
}

function displayDailySheet(data) {
    const tbody = document.getElementById('sheet-body');
    if (!tbody) return;
    
    tbody.innerHTML = '';
    data.forEach(student => {
        const row = document.createElement('tr');
        const statusClass = student.is_present ? 'present' : 'absent';
        const statusText = student.is_present ? 'Present' : 'Absent';
        
        row.innerHTML = `
            <td>${student.roll_number}</td>
            <td>${student.name}</td>
            <td><span class="dept-badge">${student.department || 'N/A'}</span> <span class="year-badge">${student.year || ''}</span></td>
            <td><span class="status-badge ${statusClass}">${statusText}</span></td>
            <td>
                <button class="btn-sm ${student.is_present ? 'btn-danger' : 'btn-success'}" 
                        onclick="toggleAttendance(${student.id}, ${!student.is_present})">
                    ${student.is_present ? 'Mark Absent' : 'Mark Present'}
                </button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

async function toggleAttendance(studentId, present) {
    const subject = document.getElementById('current-subject-select')?.value || 'General';
    try {
        const response = await fetch('/api/attendance/toggle', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ student_id: studentId, present, subject })
        });
        
        if (response.ok) {
            showToast(`Attendance updated`, 'success');
            fetchDailySheet();
        }
    } catch (error) {
        console.error('Failed to toggle attendance:', error);
    }
}

function showDailySheet() {
    const navLinks = document.querySelectorAll('.nav-link');
    const views = document.querySelectorAll('.view-content');
    
    navLinks.forEach(l => {
        l.classList.remove('active');
        if (l.getAttribute('data-target') === 'daily-sheet') {
            l.classList.add('active');
        }
    });
    
    views.forEach(view => {
        view.classList.remove('active');
        if (view.id === 'daily-sheet-view') {
            view.classList.add('active');
        }
    });
    
    fetchDailySheet();
}

function applyRoleRestrictions() {
    if (!currentUser) return;
    
    const role = currentUser.role;

    // Admin only
    const adminLinks = ['users', 'manage-classes', 'settings'];
    adminLinks.forEach(target => {
        const link = document.querySelector(`.nav-link[data-target="${target}"]`);
        if (link) link.style.display = role === 'Admin' ? 'flex' : 'none';
    });
    
    // Staff only
    const staffLinks = ['daily-sheet', 'reports', 'analytics', 'students'];
    staffLinks.forEach(target => {
        const link = document.querySelector(`.nav-link[data-target="${target}"]`);
        if (link) link.style.display = (role === 'Admin' || role === 'Teacher') ? 'flex' : 'none';
    });

    // Student UI adjustments
    const dashTitle = document.querySelector('.header-left h1');
    const dashSub = document.querySelector('.header-left p');
    const chartsSection = document.querySelector('.dashboard-charts');
    const actionsSection = document.querySelector('.quick-actions-section');
    const subjectSelector = document.querySelector('.subject-selector-ui');
    
    if (role === 'Student') {
        if (dashTitle) dashTitle.textContent = "My Attendance Dashboard";
        if (dashSub) dashSub.textContent = "Track your personal attendance records";
        
        if (chartsSection) chartsSection.style.display = 'none';
        if (actionsSection) actionsSection.style.display = 'none';
        if (subjectSelector) subjectSelector.style.display = 'none';
        
        // Relabel navigation history 
        const historyLink = document.querySelector('.nav-link[data-target="attendance-sheet"] span');
        if (historyLink) historyLink.textContent = "My History";
        
    } else {
        if (dashTitle) dashTitle.textContent = "Attendance Dashboard";
        if (dashSub) dashSub.textContent = "Real-time tracking & analytics system";
        
        if (chartsSection) chartsSection.style.display = 'block';
        if (actionsSection) actionsSection.style.display = 'block';
        if (subjectSelector) subjectSelector.style.display = 'flex';
        
        const historyLink = document.querySelector('.nav-link[data-target="attendance-sheet"] span');
        // if link doesn't have a span we use text content but we have <i> History right now so we cant just set text content. But we don't have a span initially.
    }

    // Lock subject select for teachers
    const subjectSelect = document.getElementById('current-subject-select');
    if (subjectSelect && role === 'Teacher' && currentUser.assigned_subject !== 'All') {
        subjectSelect.value = currentUser.assigned_subject;
        subjectSelect.disabled = true;
    }
}

// User Modal Role Toggle
document.querySelector('#user-modal [name="role"]')?.addEventListener('change', (e) => {
    const assignedSubGroup = document.querySelector('#modal-assigned-subject').closest('.form-group');
    if (assignedSubGroup) {
        assignedSubGroup.style.display = e.target.value === 'Teacher' ? 'block' : 'none';
    }
});

// Student Modal Auto-Detection
document.getElementById('modal-roll')?.addEventListener('input', (e) => {
    const roll = e.target.value.toUpperCase();
    const deptSelect = document.getElementById('modal-dept');
    const yearSelect = document.getElementById('modal-year');
    
    // Example: ENTC25001 -> Dept=ENTC, Year=FE (25 is 2025 intake)
    const depts = ['ENTC', 'CS', 'IT', 'MECH', 'CIVIL'];
    depts.forEach(d => {
        if (roll.startsWith(d)) deptSelect.value = d;
    });
    
    if (roll.includes('25')) yearSelect.value = 'FE';
    else if (roll.includes('24')) yearSelect.value = 'SE';
    else if (roll.includes('23')) yearSelect.value = 'TE';
    else if (roll.includes('22')) yearSelect.value = 'BE';
});

// --- MANAGEMENT MODULE (Dept, Subjects, Sessions, Rules) ---

async function showMTab(tab) {
    document.querySelectorAll('.m-tab-content').forEach(c => c.classList.remove('active'));
    document.querySelectorAll('.m-tab-btn').forEach(b => b.classList.remove('active'));
    
    const targetTab = document.getElementById(`m-tab-${tab}`);
    if (targetTab) targetTab.classList.add('active');
    
    // Find the button that was clicked and mark it active
    const btn = Array.from(document.querySelectorAll('.m-tab-btn')).find(b => b.textContent.toLowerCase().includes(tab));
    if (btn) btn.classList.add('active');
    
    if (tab === 'depts' || tab === 'Departments') loadDepts();
    if (tab === 'subjects' || tab === 'Subjects') loadSubjects();
    if (tab === 'sessions' || tab === 'Session Timings') loadSessions();
}

async function loadDepts() {
    const res = await makeAuthenticatedRequest('/api/admin/departments');
    if (res && res.ok) {
        const depts = await res.json();
        const tbody = document.getElementById('depts-table-body');
        if (tbody) {
            tbody.innerHTML = depts.map(d => `
                <tr>
                    <td>${d.id}</td>
                    <td>${d.name}</td>
                    <td>${d.code}</td>
                    <td>
                        <button class="btn-sm btn-danger" onclick="deleteDept(${d.id})"><i class="fas fa-trash"></i></button>
                    </td>
                </tr>
            `).join('');
        }
        
        // Update modals
        const modalDept = document.getElementById('modal-dept');
        if (modalDept) {
            const current = modalDept.value;
            modalDept.innerHTML = `<option value="">Select Department</option>` + 
                depts.map(d => `<option value="${d.code}">${d.name}</option>`).join('');
            modalDept.value = current;
        }

        const subDeptSelect = document.getElementById('subject-dept-id');
        if (subDeptSelect) {
            subDeptSelect.innerHTML = `<option value="">Select Department</option>` +
                depts.map(d => `<option value="${d.id}">${d.name}</option>`).join('');
        }
    }
}

async function saveDepartment() {
    const name = document.getElementById('dept-name').value;
    const code = document.getElementById('dept-code').value;
    if (!name || !code) return showToast('Please fill all fields', 'error');
    
    const res = await makeAuthenticatedRequest('/api/admin/departments', {
        method: 'POST',
        body: JSON.stringify({ name, code })
    });
    if (res && res.ok) {
        showToast('Department saved', 'success');
        closeModal('dept-modal');
        loadDepts();
    }
}

async function deleteDept(id) {
    if (!confirm('Are you sure? Removing a department might affect subjects.')) return;
    const res = await makeAuthenticatedRequest(`/api/admin/departments/${id}`, { method: 'DELETE' });
    if (res && res.ok) { loadDepts(); showToast('Department removed', 'success'); }
}

async function loadSubjects() {
    const res = await makeAuthenticatedRequest('/api/admin/subjects');
    if (res && res.ok) {
        const subjects = await res.json();
        const tbody = document.getElementById('subjects-table-body');
        if (tbody) {
            tbody.innerHTML = subjects.map(s => `
                <tr>
                    <td>${s.id}</td>
                    <td>${s.name}</td>
                    <td>${s.code}</td>
                    <td>${s.department_name || 'N/A'}</td>
                    <td><button class="btn-sm btn-danger" onclick="deleteSubject(${s.id})"><i class="fas fa-trash"></i></button></td>
                </tr>
            `).join('');
        }
        
        const userSub = document.getElementById('modal-assigned-subject');
        if (userSub) {
            const current = userSub.value;
            userSub.innerHTML = `<option value="All">All Subjects</option>` + 
                subjects.map(s => `<option value="${s.name}">${s.name}</option>`).join('');
            userSub.value = current;
        }
        
        const subFilter = document.getElementById('current-subject-select');
        if (subFilter) {
            const current = subFilter.value;
            subFilter.innerHTML = `<option value="General">General</option>` + 
                subjects.map(s => `<option value="${s.name}">${s.name}</option>`).join('');
            subFilter.value = current;
        }

        const sessSubSelect = document.getElementById('session-subject-id');
        if (sessSubSelect) {
            sessSubSelect.innerHTML = `<option value="">Select Subject</option>` +
                subjects.map(s => `<option value="${s.id}">${s.name}</option>`).join('');
        }
    }
}

async function saveSubject() {
    const name = document.getElementById('subject-name').value;
    const code = document.getElementById('subject-code').value;
    const dept_id = document.getElementById('subject-dept-id').value;
    
    if (!name || !dept_id) return showToast('Name and Department required', 'error');

    const res = await makeAuthenticatedRequest('/api/admin/subjects', {
        method: 'POST',
        body: JSON.stringify({ name, code, department_id: dept_id })
    });
    if (res && res.ok) { 
        showToast('Subject saved', 'success');
        closeModal('subject-modal'); 
        loadSubjects(); 
    }
}

async function deleteSubject(id) {
    if (!confirm('Are you sure?')) return;
    const res = await makeAuthenticatedRequest(`/api/admin/subjects/${id}`, { method: 'DELETE' });
    if (res && res.ok) {
        showToast('Subject removed', 'success');
        loadSubjects();
    }
}

async function loadSessions() {
    const res = await makeAuthenticatedRequest('/api/admin/sessions');
    if (res && res.ok) {
        const data = await res.json();
        const tbody = document.getElementById('sessions-table-body');
        if (tbody) {
            tbody.innerHTML = data.map(s => `
                <tr>
                    <td>${s.subject_real_name || s.subject_name}</td>
                    <td>${s.start_time}</td>
                    <td>${s.end_time}</td>
                    <td><button class="btn-sm btn-danger" onclick="deleteSession(${s.id})"><i class="fas fa-trash"></i></button></td>
                </tr>
            `).join('');
        }
    }
}

async function saveSession() {
    const sub_id = document.getElementById('session-subject-id').value;
    const start = document.getElementById('session-start').value;
    const end = document.getElementById('session-end').value;
    
    if (!sub_id || !start || !end) return showToast('Please fill all fields', 'error');

    const res = await makeAuthenticatedRequest('/api/admin/sessions', {
        method: 'POST',
        body: JSON.stringify({ subject_id: sub_id, start_time: start, end_time: end })
    });
    if (res && res.ok) { 
        showToast('Session timing saved', 'success');
        closeModal('session-modal'); 
        loadSessions(); 
    }
}

async function deleteSession(id) {
    if (!confirm('Are you sure?')) return;
    const res = await makeAuthenticatedRequest(`/api/admin/sessions/${id}`, { method: 'DELETE' });
    if (res && res.ok) {
        showToast('Session timing removed', 'success');
        loadSessions();
    }
}

async function loadConfig() {
    const res = await makeAuthenticatedRequest('/api/admin/config');
    if (res && res.ok) {
        const config = await res.json();
        const minPctInput = document.getElementById('rule-min-attendance');
        if (minPctInput) minPctInput.value = config.min_attendance_percentage || 75;
    }
}

async function saveRules() {
    const min_attendance = document.getElementById('rule-min-attendance').value;
    const res = await makeAuthenticatedRequest('/api/admin/config', {
        method: 'POST',
        body: JSON.stringify({ min_attendance_percentage: min_attendance })
    });
    if (res && res.ok) showToast('Rules updated successfully', 'success');
}

// --- UI UTILITY FUNCTIONS ---

/**
 * Shows a toast notification
 * @param {string} message - Message to display
 * @param {string} type - 'success', 'error', 'info', 'warning'
 * @param {number} duration - Delay in ms
 */
function showToast(message, type = 'info', duration = 4000) {
    const container = document.getElementById('toast-container');
    if (!container) return;

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    // Icon mapping
    const icons = {
        success: 'fa-check-circle',
        error: 'fa-exclamation-circle',
        info: 'fa-info-circle',
        warning: 'fa-exclamation-triangle'
    };
    
    toast.innerHTML = `
        <i class="fas ${icons[type] || icons.info}"></i>
        <span>${message}</span>
    `;
    
    container.appendChild(toast);
    
    // Animate in
    setTimeout(() => toast.classList.add('show'), 10);
    
    // Auto remove
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 500);
    }, duration);
}

/**
 * Toggles global system loader
 * @param {boolean} show 
 * @param {string} text 
 */
function toggleGlobalLoader(show, text = 'SYNCING SYSTEM...') {
    const loader = document.getElementById('global-loader');
    if (!loader) return;
    
    const textEl = loader.querySelector('.loader-text');
    if (textEl) textEl.textContent = text;
    
    if (show) {
        loader.classList.add('active');
    } else {
        loader.classList.remove('active');
    }
}

/**
 * Mobile Sidebar Toggle
 */
function toggleSidebar() {
    const sidebar = document.querySelector('.sidebar');
    const overlay = document.getElementById('sidebar-overlay');
    
    if (sidebar) sidebar.classList.toggle('active');
    if (overlay) overlay.classList.toggle('active');
}

// Update existing loading functions for better UX
function showLoading(show) {
    const tableEl = document.querySelector('#attendance-sheet-view .table-container table');
    if (show) {
        if (tableEl) tableEl.style.opacity = '0.5';
        toggleGlobalLoader(true, 'FETCHING ATTENDANCE...');
    } else {
        if (tableEl) tableEl.style.opacity = '1';
        toggleGlobalLoader(false);
    }
}

function showStudentsLoading(show) {
    if (show) {
        toggleGlobalLoader(true, 'LOADING STUDENTS...');
    } else {
        toggleGlobalLoader(false);
    }
}

// Close sidebar on navigate (for mobile)
const originalShowView = window.showView || function(){};
window.showView = function(viewId) {
    // Call original if it exists
    const views = document.querySelectorAll('.view-content');
    const navLinks = document.querySelectorAll('.nav-link');
    
    views.forEach(v => v.classList.remove('active'));
    navLinks.forEach(l => l.classList.remove('active'));
    
    const targetView = document.getElementById(viewId);
    if (targetView) targetView.classList.add('active');
    
    const targetLink = document.querySelector(`.nav-link[data-target="${viewId.replace('-view', '')}"]`);
    if (targetLink) targetLink.classList.add('active');
    
    // Close sidebar on mobile
    if (window.innerWidth <= 1024) {
        const sidebar = document.querySelector('.sidebar');
        const overlay = document.getElementById('sidebar-overlay');
        if (sidebar) sidebar.classList.remove('active');
        if (overlay) overlay.classList.remove('active');
    }
    
    // Handle specific view loading
    const target = viewId.replace('-view', '');
    if (target === 'dashboard') loadDashboardData();
    if (target === 'students') loadStudents();
    if (target === 'attendance-sheet') loadAttendanceSheet();
    if (target === 'daily-sheet') fetchDailySheet();
    if (target === 'users' && currentUser?.role === 'Admin') loadUsers();
    if (target === 'reports') {
        const reportDate = document.getElementById('report-main-date');
        if (reportDate) reportDate.value = new Date().toISOString().split('T')[0];
        loadReports();
    }
    if (target === 'analytics') typeof loadAnalytics === 'function' && loadAnalytics();
    if (target === 'manage-classes' && currentUser?.role === 'Admin') loadDepts();
    if (target === 'notifications') typeof loadNotifications === 'function' && loadNotifications();
    if (target === 'profile') loadProfile();
    if (target === 'settings') loadConfig();
};

    